# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tests for emergent question carrier in worker outcome file (qchan-01 68qag-qum61 E-01..E-06).

Guards that:
1. Pure validator validate_questions never raises and returns QuestionsVerdict (valid, absent, malformed).
2. Question bounds, required keys, id6 validation, item_id6 match, duplicate id detection, and 20-entry cap.
3. Deterministic question_fingerprint with Unicode NFKC, casefolding, whitespace collapsing, trailing
   punctuation stripping, and sorted normalized option labels, identical on both hosts.
4. Rendered execute prompts on both hosts cite askme three-way sort and contain questions[] schema literal,
   with no contradictory deferred question instruction.
5. Review prompts are byte-identical when non-isolated and carry lane outcome path when isolated.
6. Driver intake in execute_item_core records attempt["questions_verdict"] for execute and review turns,
   enforces freshness, emits questions-malformed event for malformed questions, and treats stale outcomes as absent.
7. A30 carrier separation: AW_MISSING_INPUT token vs questions[] array remain completely disjoint.
"""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock


from agent_workflows import lane_containment, question_schema, runner_shared
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests.support import coordinator_role
from tests.record_builder import RecordBuilder


def _create_test_repo(root: Path) -> Path:
    """Initialize a git repo with required .aw structure and commit."""
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "commit.gpgsign", "false"], cwd=repo, check=True)

    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/runs/\n", encoding="utf-8"
    )
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")

    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "backlog" / "open").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "releases").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "pending" / ".gitkeep").write_text(
        "", encoding="utf-8"
    )
    (repo / ".aw" / "records" / "backlog" / "open" / ".gitkeep").write_text(
        "", encoding="utf-8"
    )

    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "initial repo commit"], cwd=repo, check=True
    )
    return repo


def _create_plan_file(
    repo: Path,
    id6: str,
    *,
    setid: str = "testset",
    order: int = 1,
    status: str = "approved",
    action: str = "execute",
) -> Path:
    """Create a conforming plan file under .aw/records/plans/pending/."""
    plans_dir = repo / ".aw" / "records" / "plans" / "pending"
    plans_dir.mkdir(parents=True, exist_ok=True)
    plan_path = plans_dir / f"20261017-{setid}-{order:02d}-{id6}-plan.ipd.md"

    content = RecordBuilder().plan(
        title=f"Test Plan {id6}",
        plan_role="child",
        status=status,
        set=setid,
        order=order,
        id6=id6,
        priority="medium",
        work_kind="feature",
        scope_paths="README.md",
        body="## Detailed Implementation Checklist (TODO)\n- [ ] E-01 Do work\n- [ ] V-01 Verify work",
        text_only=True,
    )
    plan_path.write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", str(plan_path)], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", f"add plan {id6}"], cwd=repo, check=True)
    return plan_path


def _make_fake_agent_script(tmp_path: Path) -> Path:
    """Create a fake agent script that handles prompts, outcomes, and tokens."""
    from tests import support

    return support.make_fake_executable(
        tmp_path / "fake_agent",
        """#!/usr/bin/env python3
import json, os, re, sys
from pathlib import Path

# Print standard stream lines
print(json.dumps({"event": "init", "conversation_id": "ses-1", "init": {"model": "test-model"}}), flush=True)
print(json.dumps({"type": "text", "sessionID": "ses-1", "part": {"text": "working"}}), flush=True)

all_text = ""
for arg in sys.argv[1:]:
    if "Required JSON outcome:" in arg:
        all_text = arg
        break
    if Path(arg).is_file():
        try:
            content = Path(arg).read_text(encoding="utf-8")
            if "Required JSON outcome:" in content:
                all_text = content
                break
        except Exception:
            pass

payload_file = os.environ.get("FAKE_PAYLOAD_FILE")
payload_json = os.environ.get("FAKE_PAYLOAD_JSON")
emit_token = os.environ.get("FAKE_EMIT_TOKEN")

if emit_token:
    print(emit_token, flush=True)

if payload_file and Path(payload_file).is_file():
    payload_content = Path(payload_file).read_text(encoding="utf-8")
elif payload_json is not None:
    payload_content = payload_json
else:
    payload_content = json.dumps({"disposition": "executed", "defect_report": {"state": "none-found", "findings": []}, "pushed": False})

if payload_content != "__SUPPRESS_OUTCOME__" and all_text:
    m = re.search(r"Required JSON outcome: (\\S+)", all_text)
    if m:
        p = Path(m.group(1))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(payload_content, encoding="utf-8")

    m_pos = re.search(r"Queue position: (\\d+)", all_text)
    m_id6 = re.search(r"Assigned IPD: (\\w+)", all_text)
    m_rd = re.search(r"(?:Run directory|Run root): (\\S+)", all_text)
    if m_pos and m_id6 and m_rd:
        pos = int(m_pos.group(1))
        id6 = m_id6.group(1)
        rd = Path(m_rd.group(1))
        out_dir = rd / "outcomes"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{pos:02d}-{id6}.json").write_text(payload_content, encoding="utf-8")

sys.exit(0)
""",
    )


class TestQuestionValidator(unittest.TestCase):
    """E-01: Pure validator unit tests for validate_questions (aw.question/v2 + v1 compat)."""

    def setUp(self) -> None:
        self.item_id6 = "68qag-qum61"
        self.valid_q: dict[str, Any] = {
            "schema": "aw.question/v2",
            "qid": "q-design",
            "artifact_id": self.item_id6,
            "set_id": "runneroq",
            "question_kind": "choice",
            "subject_and_purpose": "This plan updates the question carrier. Which architecture pattern should be adopted?",
            "blocking": True,
            "evidence": ["spec 95cah-bic45 R-02", "plan 68qag-qum61 E-01"],
            "options": [
                {
                    "label": "Pattern A",
                    "description": "Keeps one shared validator with lower drift risk.",
                },
                {
                    "label": "Pattern B",
                    "description": "Allows per-host divergence at higher maintenance cost.",
                },
            ],
            "recommendation": {
                "option": 1,
                "reason": "One shared validator prevents host drift.",
                "strength": "strong",
            },
            "uncertainty": None,
            "allow_free_text": True,
        }
        self.valid_v1_q: dict[str, Any] = {
            "question_id": "q-design",
            "text": "This plan updates the question carrier. Which architecture pattern should be adopted?",
            "artifact_id6": self.item_id6,
            "gates_verdict": True,
            "evidence": ["spec 95cah-bic45 R-02", "plan 68qag-qum61 E-01"],
            "options": ["Pattern A", "Pattern B"],
            "allow_free_text": True,
        }

    def test_absent_questions(self) -> None:
        """Absent verdict for None, empty mapping, empty list, or None questions key."""
        for empty_val in (None, {}, {"questions": None}, {"questions": []}, []):
            v = runner_shared.validate_questions(empty_val, item_id6=self.item_id6)
            self.assertTrue(v.is_absent)
            self.assertFalse(v.is_valid)
            self.assertFalse(v.is_malformed)
            self.assertEqual(v.questions, ())
            self.assertEqual(v.violations, ())

    def test_valid_single_and_multiple_questions(self) -> None:
        """Valid verdict for conforming v2 worker outcomes (list and single dict)."""
        v1 = runner_shared.validate_questions(
            {"questions": [self.valid_q]}, item_id6=self.item_id6
        )
        self.assertTrue(v1.is_valid, v1.violations)
        self.assertFalse(v1.is_absent)
        self.assertFalse(v1.is_malformed)
        self.assertEqual(len(v1.questions), 1)
        self.assertEqual(v1.violations, ())
        q = v1.questions[0]
        self.assertEqual(q["schema"], "aw.question/v2")
        self.assertEqual(q["qid"], "q-design")
        self.assertEqual(q["artifact_id"], self.item_id6)
        self.assertEqual(q["set_id"], "runneroq")
        self.assertTrue(q["blocking"])
        self.assertEqual(
            q["evidence"], ["spec 95cah-bic45 R-02", "plan 68qag-qum61 E-01"]
        )
        self.assertEqual(
            [opt["label"] for opt in q["options"]], ["Pattern A", "Pattern B"]
        )
        self.assertEqual(q["recommendation"]["option"], 1)
        self.assertEqual(q["recommendation"]["strength"], "strong")
        self.assertTrue(q["allow_free_text"])
        self.assertEqual(len(q["fingerprint"]), 16)
        self.assertEqual(q["fingerprint"], question_schema.question_fingerprint_v2(q))

        # Single-question v2 dict accepted directly
        v_single = runner_shared.validate_questions(
            self.valid_q, item_id6=self.item_id6
        )
        self.assertTrue(v_single.is_valid, v_single.violations)
        self.assertEqual(len(v_single.questions), 1)
        self.assertEqual(v_single.questions[0]["qid"], "q-design")

        # Multiple questions
        q2 = dict(self.valid_q, qid="q-schema")
        v2 = runner_shared.validate_questions(
            {"questions": [self.valid_q, q2]}, item_id6=self.item_id6
        )
        self.assertTrue(v2.is_valid, v2.violations)
        self.assertEqual(len(v2.questions), 2)

    def test_v1_worker_entry_normalized_and_accepted(self) -> None:
        """Legacy v1 worker entries (explicit v1 schema or omitted schema with text) normalize cleanly."""
        for variant in (
            self.valid_v1_q,
            dict(self.valid_v1_q, schema="aw.question/v1"),
        ):
            v = runner_shared.validate_questions(
                {"questions": [variant]}, item_id6=self.item_id6
            )
            self.assertTrue(v.is_valid, v.violations)
            self.assertEqual(len(v.questions), 1)
            q = v.questions[0]
            self.assertEqual(q["schema"], "aw.question/v2")
            self.assertEqual(q["qid"], "q-design")
            self.assertEqual(q["artifact_id"], self.item_id6)
            self.assertEqual(q["subject_and_purpose"], self.valid_v1_q["text"])
            self.assertTrue(q["blocking"])
            self.assertEqual(
                q["fingerprint"], question_schema.question_fingerprint_v2(self.valid_q)
            )

        # Single-question v1 dict also accepted
        v_single = runner_shared.validate_questions(
            self.valid_v1_q, item_id6=self.item_id6
        )
        self.assertTrue(v_single.is_valid, v_single.violations)

    def test_malformed_v2_bad_strength_not_masked_by_v1_normalization(self) -> None:
        """A malformed v2 entry with invalid recommendation.strength fails naming recommendation.strength."""
        bad_v2 = dict(
            self.valid_q,
            recommendation={
                "option": 1,
                "reason": "Preferred option.",
                "strength": "super-duper",
            },
        )
        v = runner_shared.validate_questions(
            {"questions": [bad_v2]}, item_id6=self.item_id6
        )
        self.assertTrue(v.is_malformed)
        self.assertTrue(
            any("recommendation.strength" in msg for msg in v.violations),
            v.violations,
        )

    def test_raw_outcome_has_gating_question_v2_blocking(self) -> None:
        """_raw_outcome_has_gating_question respects v2 blocking and legacy gates_verdict."""
        self.assertFalse(
            runner_shared._raw_outcome_has_gating_question(
                {"questions": [{"blocking": False}]}
            )
        )
        self.assertTrue(
            runner_shared._raw_outcome_has_gating_question(
                {"questions": [{"blocking": True}]}
            )
        )
        self.assertFalse(
            runner_shared._raw_outcome_has_gating_question(
                {"questions": [{"gates_verdict": False}]}
            )
        )
        self.assertTrue(
            runner_shared._raw_outcome_has_gating_question(
                {"questions": [{"gates_verdict": True}]}
            )
        )

    def test_malformed_missing_required_fields(self) -> None:
        """Each missing required v2 field yields a diagnostic naming the field."""
        required_fields = [
            "schema",
            "qid",
            "artifact_id",
            "set_id",
            "subject_and_purpose",
            "blocking",
            "evidence",
            "options",
            "recommendation",
        ]
        for field in required_fields:
            bad_q = dict(self.valid_q)
            del bad_q[field]
            v = runner_shared.validate_questions(
                {"questions": [bad_q]}, item_id6=self.item_id6
            )
            self.assertTrue(v.is_malformed, f"expected malformed when missing {field}")
            self.assertTrue(
                any(field in msg for msg in v.violations),
                f"expected {field!r} in {v.violations}",
            )

    def test_malformed_over_length_and_empty_text(self) -> None:
        """Over-length (> MAX_SUBJECT_AND_PURPOSE_LENGTH) and empty subject_and_purpose yield named violations."""
        max_len = question_schema.MAX_SUBJECT_AND_PURPOSE_LENGTH
        self.assertEqual(runner_shared.QUESTION_TEXT_MAX_LENGTH, max_len)
        ok_at_cap = dict(self.valid_q, subject_and_purpose="x" * max_len)
        v_ok = runner_shared.validate_questions(
            {"questions": [ok_at_cap]}, item_id6=self.item_id6
        )
        self.assertTrue(v_ok.is_valid, v_ok.violations)

        bad_over = dict(self.valid_q, subject_and_purpose="x" * (max_len + 1))
        v_over = runner_shared.validate_questions(
            {"questions": [bad_over]}, item_id6=self.item_id6
        )
        self.assertTrue(v_over.is_malformed)
        self.assertIn("subject_and_purpose", v_over.violations[0])
        self.assertIn(f"exceeds {max_len}", v_over.violations[0])

        bad_empty = dict(self.valid_q, subject_and_purpose="   ")
        v_empty = runner_shared.validate_questions(
            {"questions": [bad_empty]}, item_id6=self.item_id6
        )
        self.assertTrue(v_empty.is_malformed)
        self.assertIn("subject_and_purpose", v_empty.violations[0])
        self.assertIn("non-empty", v_empty.violations[0])

    def test_malformed_invalid_question_id(self) -> None:
        """Worker qid must match [A-Za-z0-9._-]{1,40}."""
        bad_chars = dict(self.valid_q, qid="bad id with spaces!")
        v = runner_shared.validate_questions(
            {"questions": [bad_chars]}, item_id6=self.item_id6
        )
        self.assertTrue(v.is_malformed)
        self.assertIn("qid", v.violations[0])

    def test_malformed_bad_artifact_id6(self) -> None:
        """artifact_id must be a valid canonical artifact ID."""
        bad_id6 = dict(self.valid_q, artifact_id="not_an_id6")
        v = runner_shared.validate_questions(
            {"questions": [bad_id6]}, item_id6=self.item_id6
        )
        self.assertTrue(v.is_malformed)
        self.assertIn("artifact_id", v.violations[0])

    def test_malformed_artifact_id6_mismatch(self) -> None:
        """artifact_id mismatch with item_id6 yields a diagnostic naming both values."""
        diff_id6 = "other9"
        bad_mismatch = dict(self.valid_q, artifact_id=diff_id6)
        v = runner_shared.validate_questions(
            {"questions": [bad_mismatch]}, item_id6=self.item_id6
        )
        self.assertTrue(v.is_malformed)
        self.assertEqual(len(v.violations), 1)
        self.assertIn("artifact_id", v.violations[0])
        self.assertIn(diff_id6, v.violations[0])
        self.assertIn(self.item_id6, v.violations[0])

    def test_malformed_duplicate_question_id(self) -> None:
        """Duplicate qid makes the later entry malformed while first survives."""
        dup_q = dict(self.valid_q, subject_and_purpose="Another question with same id")
        v = runner_shared.validate_questions(
            {"questions": [self.valid_q, dup_q]}, item_id6=self.item_id6
        )
        self.assertTrue(v.is_malformed)
        self.assertEqual(len(v.questions), 1)
        self.assertEqual(len(v.violations), 1)
        self.assertIn("duplicate", v.violations[0])
        self.assertIn("qid", v.violations[0])
        self.assertIn(self.valid_q["qid"], v.violations[0])

    def test_malformed_options_bounds_and_types(self) -> None:
        """Choice options count must be 2..8, each label <= 140 chars."""
        bad_too_few = dict(
            self.valid_q,
            options=[{"label": "single", "description": "only one option"}],
        )
        v1 = runner_shared.validate_questions(
            {"questions": [bad_too_few]}, item_id6=self.item_id6
        )
        self.assertTrue(v1.is_malformed)
        self.assertTrue(any("options" in m for m in v1.violations))

        bad_too_many = dict(
            self.valid_q,
            options=[{"label": str(i), "description": f"desc {i}"} for i in range(9)],
        )
        v2 = runner_shared.validate_questions(
            {"questions": [bad_too_many]}, item_id6=self.item_id6
        )
        self.assertTrue(v2.is_malformed)
        self.assertTrue(any("options" in m for m in v2.violations))

        bad_opt_len = dict(
            self.valid_q,
            options=[
                {
                    "label": "A" * (question_schema.MAX_OPTION_LABEL_LENGTH + 1),
                    "description": "desc a",
                },
                {"label": "B", "description": "desc b"},
            ],
        )
        v3 = runner_shared.validate_questions(
            {"questions": [bad_opt_len]}, item_id6=self.item_id6
        )
        self.assertTrue(v3.is_malformed)
        self.assertTrue(any("options[0].label" in m for m in v3.violations))

    def test_malformed_evidence_bounds(self) -> None:
        """Evidence count <= MAX_EVIDENCE_ITEMS (12), items <= MAX_EVIDENCE_ITEM_LENGTH (400) chars."""
        bad_ev_count = dict(
            self.valid_q,
            evidence=[f"ev{i}" for i in range(question_schema.MAX_EVIDENCE_ITEMS + 1)],
        )
        v1 = runner_shared.validate_questions(
            {"questions": [bad_ev_count]}, item_id6=self.item_id6
        )
        self.assertTrue(v1.is_malformed)
        self.assertIn("evidence", v1.violations[0])

        bad_ev_len = dict(
            self.valid_q,
            evidence=["e" * (question_schema.MAX_EVIDENCE_ITEM_LENGTH + 1)],
        )
        v2 = runner_shared.validate_questions(
            {"questions": [bad_ev_len]}, item_id6=self.item_id6
        )
        self.assertTrue(v2.is_malformed)
        self.assertIn("evidence", v2.violations[0])

    def test_malformed_21st_entry_cap(self) -> None:
        """Array past 20 entries yields violation naming count, first 20 survive."""
        questions_21 = [dict(self.valid_q, qid=f"q{i:02d}") for i in range(21)]
        v = runner_shared.validate_questions(
            {"questions": questions_21}, item_id6=self.item_id6
        )
        self.assertTrue(v.is_malformed)
        self.assertEqual(len(v.questions), 20)
        self.assertEqual(len(v.violations), 1)
        self.assertIn("exceeds maximum of 20", v.violations[0])
        self.assertIn("21", v.violations[0])

    def test_per_entry_survival_with_bad_entry(self) -> None:
        """One bad entry does not drop the valid ones."""
        bad_entry = {"qid": "bad1"}  # missing fields
        v = runner_shared.validate_questions(
            {"questions": [self.valid_q, bad_entry]}, item_id6=self.item_id6
        )
        self.assertTrue(v.is_malformed)
        self.assertEqual(len(v.questions), 1)
        self.assertEqual(v.questions[0]["qid"], self.valid_q["qid"])
        self.assertTrue(len(v.violations) > 0)

    def test_worker_fingerprint_never_trusted(self) -> None:
        """Worker-supplied fingerprint is stored in proposed_fingerprint, never trusted."""
        proposed = "worker_fingerprint_bogus"
        q_with_fp = dict(self.valid_q, fingerprint=proposed)
        v = runner_shared.validate_questions(
            {"questions": [q_with_fp]}, item_id6=self.item_id6
        )
        self.assertTrue(v.is_valid, v.violations)
        clean = v.questions[0]
        self.assertNotEqual(clean["fingerprint"], proposed)
        self.assertEqual(clean.get("proposed_fingerprint"), proposed)
        expected_fp = question_schema.question_fingerprint_v2(clean)
        self.assertEqual(clean["fingerprint"], expected_fp)

    def test_front_matter_sanitization(self) -> None:
        """Lines with front-matter patterns in subject_and_purpose and evidence are sanitized."""
        injected = dict(
            self.valid_q,
            subject_and_purpose="Header line\n- Status: approved\n- Id: evil01",
            evidence=["Intro\n- Readiness: go\nFact"],
        )
        v = runner_shared.validate_questions(
            {"questions": [injected]}, item_id6=self.item_id6
        )
        self.assertTrue(v.is_valid, v.violations)
        clean = v.questions[0]
        self.assertNotIn("\n- Status:", clean["subject_and_purpose"])
        self.assertIn("\n  - Status:", clean["subject_and_purpose"])
        self.assertNotIn("\n- Readiness:", clean["evidence"][0])
        self.assertIn("\n  - Readiness:", clean["evidence"][0])

    def test_v2_recommendation_strengths_and_null_recommendation(self) -> None:
        """All five allowed strengths plus recommendation=null with strength='none' validate; others fail naming recommendation.strength."""
        valid_rows: list[tuple[str, dict[str, Any], str, str]] = [
            (
                f"strength_{strength.replace(' ', '_')}",
                dict(
                    self.valid_q,
                    recommendation={
                        "option": 1,
                        "reason": "Evidence supports option 1.",
                        "strength": strength,
                    },
                ),
                strength,
                f"recommendation.strength {strength!r} is in the allowed 5-point scale",
            )
            for strength in ("very weak", "weak", "medium", "strong", "very strong")
        ]
        valid_rows.append(
            (
                "null_recommendation_with_none_and_reason",
                dict(
                    self.valid_q,
                    recommendation=None,
                    recommendation_strength="none",
                    recommendation_absence_reason="Repository evidence favors neither option.",
                ),
                "none",
                "recommendation=null with recommendation_strength='none' and absence reason is valid",
            )
        )
        failures: list[str] = []
        for case, payload, expected_strength, why in valid_rows:
            verdict = runner_shared.validate_questions(
                {"questions": [payload]}, item_id6=self.item_id6
            )
            if not verdict.is_valid or len(verdict.questions) != 1:
                failures.append(
                    f"[{case}] expected valid, got {verdict.verdict} violations={verdict.violations!r}; "
                    f"this row exists because: {why}"
                )
            elif (
                verdict.questions[0].get("recommendation_strength") != expected_strength
            ):
                failures.append(
                    f"[{case}] expected recommendation_strength={expected_strength!r}, "
                    f"got {verdict.questions[0].get('recommendation_strength')!r}; "
                    f"this row exists because: {why}"
                )

        invalid_strength_rows: list[tuple[str, Any, str]] = [
            (
                "object_strength_none",
                "none",
                "strength 'none' is only allowed when recommendation is null",
            ),
            (
                "object_strength_unknown_high",
                "high",
                "unknown strength outside the five allowed values must be rejected",
            ),
            (
                "object_strength_empty",
                "",
                "blank strength must be rejected",
            ),
            (
                "object_strength_uppercase",
                "STRONG",
                "strength enum is exact lowercase",
            ),
        ]
        for case, bad_strength, why in invalid_strength_rows:
            payload = dict(
                self.valid_q,
                recommendation={
                    "option": 1,
                    "reason": "Preferred option.",
                    "strength": bad_strength,
                },
            )
            verdict = runner_shared.validate_questions(
                {"questions": [payload]}, item_id6=self.item_id6
            )
            if not verdict.is_malformed or not any(
                "recommendation.strength" in msg for msg in verdict.violations
            ):
                failures.append(
                    f"[{case}] expected malformed naming 'recommendation.strength', "
                    f"got {verdict.verdict} violations={verdict.violations!r}; "
                    f"this row exists because: {why}"
                )
        total = len(valid_rows) + len(invalid_strength_rows)
        self.assertEqual(
            failures,
            [],
            f"{len(failures)}/{total} recommendation strength rows failed:\n"
            + "\n".join(failures),
        )

    def test_worker_allow_free_text_false_rejected_for_v2_v1_and_surfaced_in_reask(
        self,
    ) -> None:
        """Worker entries with allow_free_text=False fail validation for both v2 and normalized v1, and questions_reask_message surfaces the violation beside allow_free_text: true."""
        v2_omitted = dict(self.valid_q)
        del v2_omitted["allow_free_text"]
        v1_omitted = dict(self.valid_v1_q)
        del v1_omitted["allow_free_text"]

        rows: list[tuple[str, dict[str, Any], bool, str]] = [
            (
                "v2_allow_free_text_true",
                dict(self.valid_q, allow_free_text=True),
                True,
                "v2 worker question with allow_free_text=True is accepted",
            ),
            (
                "v2_allow_free_text_omitted",
                v2_omitted,
                True,
                "v2 worker question omitting allow_free_text defaults to True",
            ),
            (
                "v2_allow_free_text_false",
                dict(self.valid_q, allow_free_text=False),
                False,
                "v2 worker question with allow_free_text=False must be rejected (14maq-vav20 R3.2)",
            ),
            (
                "v1_allow_free_text_omitted",
                v1_omitted,
                True,
                "normalized v1 worker question omitting allow_free_text defaults to True",
            ),
            (
                "v1_allow_free_text_false",
                dict(self.valid_v1_q, allow_free_text=False),
                False,
                "normalized v1 worker question with allow_free_text=False must be rejected (14maq-vav20 R3.2)",
            ),
        ]
        failures: list[str] = []
        v2_false_verdict: runner_shared.QuestionsVerdict | None = None
        for case, entry, expected_valid, why in rows:
            verdict = runner_shared.validate_questions(
                {"questions": [entry]}, item_id6=self.item_id6
            )
            if case == "v2_allow_free_text_false":
                v2_false_verdict = verdict
            if expected_valid:
                if (
                    not verdict.is_valid
                    or verdict.questions[0]["allow_free_text"] is not True
                ):
                    failures.append(
                        f"[{case}] expected valid with allow_free_text=True, "
                        f"got {verdict.verdict} violations={verdict.violations!r}; "
                        f"this row exists because: {why}"
                    )
            else:
                if not verdict.is_malformed or not any(
                    "allow_free_text" in msg for msg in verdict.violations
                ):
                    failures.append(
                        f"[{case}] expected malformed naming 'allow_free_text', "
                        f"got {verdict.verdict} violations={verdict.violations!r}; "
                        f"this row exists because: {why}"
                    )
        self.assertEqual(
            failures,
            [],
            f"{len(failures)}/{len(rows)} allow_free_text worker rows failed:\n"
            + "\n".join(failures),
        )
        self.assertIsNotNone(v2_false_verdict)
        assert v2_false_verdict is not None
        reask = runner_shared.questions_reask_message(
            v2_false_verdict, artifact_id6=self.item_id6
        )
        self.assertIn("allow_free_text", reask)
        self.assertIn('"allow_free_text": true', reask)


class TestFingerprintDeterminismAndParity(unittest.TestCase):
    """E-02: Normalization, determinism, and cross-host parity for question_fingerprint."""

    def test_normalization_invariance(self) -> None:
        """Case, whitespace, and trailing punctuation variants produce equal fingerprints."""
        t1 = "Should we adopt SQLite or Postgres?"
        t2 = "  should   WE  adopt sqlite or postgres ???  "
        t3 = "should we adopt sqlite or postgres."
        t4 = "SHOULD WE ADOPT SQLITE OR POSTGRES"

        fp1 = runner_shared.question_fingerprint(t1)
        fp2 = runner_shared.question_fingerprint(t2)
        fp3 = runner_shared.question_fingerprint(t3)
        fp4 = runner_shared.question_fingerprint(t4)

        self.assertEqual(fp1, fp2)
        self.assertEqual(fp1, fp3)
        self.assertEqual(fp1, fp4)
        self.assertEqual(len(fp1), 16)

    def test_option_set_sorting_and_differentiation(self) -> None:
        """Sorted normalized options produce equal fingerprints; different options differ."""
        text = "Choose database"
        opts_a = ["PostgreSQL", "SQLite"]
        opts_b = ["sqlite", "postgresql"]
        opts_diff = ["PostgreSQL", "SQLite", "MySQL"]

        fp_a = runner_shared.question_fingerprint(text, opts_a)
        fp_b = runner_shared.question_fingerprint(text, opts_b)
        fp_diff = runner_shared.question_fingerprint(text, opts_diff)

        self.assertEqual(fp_a, fp_b)
        self.assertNotEqual(fp_a, fp_diff)

    def test_host_parity(self) -> None:
        """Both hosts compute identical fingerprints through oc_runipd and agy_runipd re-exports."""
        text = "Which strategy should be used?"
        opts = ["Opt1", "Opt2"]

        fp_shared = runner_shared.question_fingerprint(text, opts)
        fp_oc = oc_runipd.question_fingerprint(text, opts)
        fp_agy = agy_runipd.question_fingerprint(text, opts)

        self.assertEqual(fp_shared, fp_oc)
        self.assertEqual(fp_shared, fp_agy)


class TestPromptContents(unittest.TestCase):
    """E-03 / E-04: Prompt content and carrier tests across execute and review turns."""

    def setUp(self) -> None:
        self.item = {
            "id6": "68qag-qum61",
            "position": 1,
            "setid": "qchan",
            "action": "execute",
        }
        self.state = {"run_id": "run-test-prompt-123", "repo": "."}
        self.run_dir = Path("/tmp/test_carrier_run_dir")
        self.plan_path = Path(".aw/records/plans/pending/test.ipd.md")

    def test_execute_prompt_on_both_hosts(self) -> None:
        """Rendered execute prompt on both hosts contains v2 questions[] literal and askme citation."""
        for mod, name in [(oc_runipd, "oc"), (agy_runipd, "agy")]:
            prompt = mod.build_prompt(
                self.item, self.state, self.run_dir, self.plan_path, False
            )
            self.assertIn(".aw/system/workflows/askme/askme.md", prompt)
            self.assertIn("Establish facts before asking", prompt)
            self.assertIn('"questions": [', prompt)
            self.assertIn('"schema": "aw.question/v2"', prompt)
            self.assertIn('"subject_and_purpose"', prompt)
            self.assertIn('"blocking": true', prompt)
            self.assertIn("`subject_and_purpose`", prompt)
            self.assertIn("`blocking: true`", prompt)
            self.assertNotIn("`option_details`", prompt)
            self.assertNotIn("`gates_verdict: true`", prompt)
            self.assertIn('"deferred_question_ids": []', prompt)
            self.assertIn("which supersedes `deferred_question_ids`", prompt)
            self.assertEqual(prompt.count("record a DEFERRED question"), 0)

    def test_review_prompt_byte_identical_when_non_isolated(self) -> None:
        """Non-isolated review prompt returns byte-identical single line."""
        item = {
            "id6": "rev001",
            "position": 2,
            "setid": "qchan",
            "action": "review",
            "review_handler": "plan-review",
        }
        prompt = runner_shared.build_review_prompt(
            item, self.state, self.run_dir, self.plan_path, Path("."), lane_root=None
        )
        self.assertEqual(prompt, f"/aw-plan-review {self.plan_path.as_posix()}")
        self.assertEqual(len(prompt.splitlines()), 1)

    def test_review_prompt_contains_carrier_when_isolated(self) -> None:
        """Isolated review prompt carries lane outcome path and askme instruction."""
        with tempfile.TemporaryDirectory() as td:
            lane_root = Path(td)
            item = {
                "id6": "rev001",
                "position": 2,
                "setid": "qchan",
                "action": "review",
                "review_handler": "plan-review",
            }
            plan_in_lane = lane_root / "test.ipd.md"
            plan_in_lane.write_text("content", encoding="utf-8")

            prompt = runner_shared.build_review_prompt(
                item,
                self.state,
                self.run_dir,
                plan_in_lane,
                Path("."),
                lane_root=lane_root,
            )
            lines = prompt.splitlines()
            self.assertEqual(lines[0], "/aw-plan-review test.ipd.md")
            self.assertIn("Required JSON outcome:", prompt)
            self.assertIn("When a material question is the HUMAN'S to decide", prompt)
            self.assertIn(".aw/system/workflows/askme/askme.md", prompt)
            # 49nop-gez63: the review turn is told to wait in the foreground, not poll.
            self.assertIn("FOREGROUND", prompt)
            self.assertIn("do not check on a background task repeatedly", prompt)
            # 23yik-coh91: review prompt prefers static reading and does not invite full-suite test runs.
            self.assertNotIn("(`aw check plans`, test runs)", prompt)
            self.assertIn("Prefer static reading", prompt)
            self.assertIn("Avoid full-suite test runs", prompt)

            # Assert directory created
            m = re.search(r"Required JSON outcome: (\S+)", prompt)
            self.assertIsNotNone(m)
            outcome_path = lane_root / m.group(1)
            self.assertTrue(outcome_path.parent.is_dir())

            # 77yag-kix62: isolated review prompt on both hosts embeds a questions[] schema
            # example that parses as JSON, passes validate_questions for the item's id6,
            # and states the QUESTION_OPTION_MAX_LENGTH limit.
            for host_mod in (oc_runipd, agy_runipd):
                host_prompt = host_mod.build_review_prompt(
                    item,
                    self.state,
                    self.run_dir,
                    plan_in_lane,
                    Path("."),
                    lane_root=lane_root,
                )
                self.assertIn(
                    f"<= {question_schema.MAX_OPTION_LABEL_LENGTH} chars",
                    host_prompt,
                )
                self.assertIn("`subject_and_purpose`", host_prompt)
                self.assertIn("`blocking: true`", host_prompt)
                self.assertNotIn("`gates_verdict: true`", host_prompt)
                self.assertNotIn("`option_details`", host_prompt)
                schema_match = re.search(
                    r'(\{\s*"questions":\s*\[.*?\]\s*\})',
                    host_prompt,
                    re.DOTALL,
                )
                self.assertIsNotNone(schema_match)
                assert schema_match is not None
                parsed_example = json.loads(schema_match.group(1))
                verdict = runner_shared.validate_questions(
                    parsed_example, item_id6="rev001"
                )
                self.assertEqual(
                    verdict.verdict,
                    runner_shared.QUESTIONS_VERDICT_VALID,
                    verdict.violations,
                )
                self.assertEqual(len(verdict.questions), 1)
                self.assertEqual(verdict.questions[0]["schema"], "aw.question/v2")
                self.assertTrue(verdict.questions[0]["blocking"])

    def test_worker_question_directives_symmetry_across_hosts_and_turn_kinds(
        self,
    ) -> None:
        """Both OpenCode and Antigravity emit identical askme, technical-writing, ASD-STE100, and allow_free_text directives on execute and isolated review turns, while preserving non-isolated review byte-identity."""
        shared_needles = (
            "When a material question is the HUMAN'S to decide under the askme three-way sort",
            "`.aw/system/workflows/askme/askme.md` 'Establish facts before asking'",
            "'Compose a question the user can answer'",
            "'Check before sending'",
            ".aw/system/workflows/technical-writing/technical-writing.md",
            "ASD-STE100",
            "short complete sentences",
            "active voice",
            "familiar words",
            "consistent terms",
            "controlled dictionary",
            "`subject_and_purpose`",
            "`evidence`",
            "`evidence_none_reason`",
            "`options`",
            "<= 140 chars",
            "`recommendation`",
            "`recommendation_absence_reason`",
            "`uncertainty`",
            "`blocking: true`",
            '"allow_free_text": true',
        )
        forbidden_tokens = (
            "`option_details`",
            "`gates_verdict: true`",
            "record a DEFERRED question",
        )
        review_item = {
            "id6": "rev001",
            "position": 2,
            "setid": "qchan",
            "action": "review",
            "review_handler": "plan-review",
        }

        with tempfile.TemporaryDirectory() as td:
            lane_root = Path(td)
            plan_in_lane = lane_root / "test.ipd.md"
            plan_in_lane.write_text("content", encoding="utf-8")

            rows: list[tuple[str, str, tuple[str, ...], str]] = []
            for host_mod, host_name in ((oc_runipd, "oc"), (agy_runipd, "agy")):
                exec_prompt = host_mod.build_prompt(
                    self.item, self.state, self.run_dir, self.plan_path, False
                )
                rows.append(
                    (
                        f"{host_name}_execute",
                        exec_prompt,
                        (
                            "(which supersedes `deferred_question_ids`)",
                            "finish all independent work",
                            "D-*",
                        ),
                        f"{host_name} execute prompt carries shared directive and execute-turn framing",
                    )
                )
                rev_isolated = host_mod.build_review_prompt(
                    review_item,
                    self.state,
                    self.run_dir,
                    plan_in_lane,
                    Path("."),
                    lane_root=lane_root,
                )
                rows.append(
                    (
                        f"{host_name}_review_isolated",
                        rev_isolated,
                        (
                            "Required JSON outcome:",
                            "Exit normally; never prompt and never wait:",
                        ),
                        f"{host_name} isolated review prompt carries shared directive and review-turn framing",
                    )
                )
                # Non-isolated review stays byte-identical on both hosts.
                rev_non_iso = host_mod.build_review_prompt(
                    review_item,
                    self.state,
                    self.run_dir,
                    self.plan_path,
                    Path("."),
                    lane_root=None,
                )
                self.assertEqual(
                    rev_non_iso,
                    f"/aw-plan-review {self.plan_path.as_posix()}",
                    f"{host_name} non-isolated review prompt drifted from single-line command",
                )

            failures: list[str] = []
            for case, prompt_text, turn_needles, why in rows:
                for needle in shared_needles + turn_needles:
                    if needle not in prompt_text:
                        failures.append(
                            f"[{case}] missing required directive substring {needle!r}; "
                            f"this row exists because: {why}"
                        )
                for bad in forbidden_tokens:
                    if bad in prompt_text:
                        failures.append(
                            f"[{case}] contains legacy forbidden token {bad!r}; "
                            f"this row exists because: {why}"
                        )
            self.assertEqual(
                failures,
                [],
                f"{len(failures)} directive assertions failed across {len(rows)} prompts:\n"
                + "\n".join(failures),
            )


class TestA10Contract(unittest.TestCase):
    """A10a / A10b / A31: Contract tests between decisions/questions register and question carrier."""

    def test_a10a_decision_row_without_question_not_parked(self) -> None:
        """Worker that resolves question from evidence records D-* row and no question in questions[]."""
        outcome_with_d_row = {
            "disposition": "executed",
            "decision_ids": ["D-01"],
            "questions": [],
            "defect_report": {"state": "none-found", "findings": []},
            "pushed": False,
        }
        v = runner_shared.validate_questions(outcome_with_d_row, item_id6="68qag-qum61")
        self.assertTrue(v.is_absent)
        self.assertEqual(len(v.questions), 0)

    def test_a10b_gating_question_recorded_in_verdict(self) -> None:
        """Worker unsure on blocking question escalates via questions[] array."""
        outcome_with_question = {
            "disposition": "executed",
            "questions": [
                {
                    "question_id": "q-blocking",
                    "text": "Human decision required for release scope",
                    "artifact_id6": "68qag-qum61",
                    "gates_verdict": True,
                    "evidence": ["ambiguous requirement in spec"],
                }
            ],
            "defect_report": {"state": "none-found", "findings": []},
            "pushed": False,
        }
        v = runner_shared.validate_questions(
            outcome_with_question, item_id6="68qag-qum61"
        )
        self.assertTrue(v.is_valid)
        self.assertEqual(len(v.questions), 1)
        self.assertTrue(v.questions[0]["blocking"])

    def test_a31_prompt_cites_askme_three_way_sort(self) -> None:
        """Prompt explicitly names the askme sort that governs decision vs ask."""
        item = {
            "id6": "68qag-qum61",
            "position": 1,
            "setid": "qchan",
            "action": "execute",
        }
        state = {"run_id": "run-test-a31", "repo": "."}
        run_dir = Path("/tmp/test_a31")
        plan_path = Path(".aw/records/plans/pending/test.ipd.md")

        prompt = runner_shared.build_prompt(
            item, state, run_dir, plan_path, False, labels=runner_shared.OC_HOST_LABELS
        )
        self.assertIn("askme three-way sort", prompt)
        self.assertIn(
            "`.aw/system/workflows/askme/askme.md` 'Establish facts before asking'",
            prompt,
        )


class TestE06DriverIntake(unittest.TestCase):
    """E-06 / V-06: Driver intake tests in execute_item_core."""

    def test_e06_execute_valid(self) -> None:
        """Scripted execute turn with valid question ends with attempt['questions_verdict']['verdict'] == 'valid'."""
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            repo = _create_test_repo(tmp_path)
            plan_file = _create_plan_file(repo, "exe001")
            fake_bin = _make_fake_agent_script(tmp_path)

            run_dir = repo / ".aw" / "records" / "runs" / "run-e06-exec"
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
            (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

            outcome_payload = {
                "disposition": "executed",
                "defect_report": {"state": "none-found", "findings": []},
                "questions": [
                    {
                        "question_id": "q-valid-1",
                        "text": "Proceed with migration?",
                        "artifact_id6": "exe001",
                        "gates_verdict": True,
                        "evidence": ["migration plan v1"],
                    }
                ],
                "pushed": False,
            }

            item: dict[str, Any] = {
                "id6": "exe001",
                "setid": "testset",
                "position": 1,
                "action": "execute",
                "status": "queued",
                "configured_file": str(plan_file),
                "attempts": [],
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-e06-exec",
                "queue": [item],
                "options": {
                    "no_verify": True,
                    "validate": False,
                    "self_finalize": False,
                    "output_mode": "quiet",
                    "opencode": str(fake_bin),
                },
            }

            with mock.patch.dict(
                os.environ, {"FAKE_PAYLOAD_JSON": json.dumps(outcome_payload)}
            ), coordinator_role():
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(len(item["attempts"]), 1)
            attempt = item["attempts"][0]
            qv = attempt.get("questions_verdict")
            self.assertIsNotNone(qv)
            self.assertEqual(qv["verdict"], "valid")
            self.assertEqual(len(qv["questions"]), 1)
            self.assertEqual(qv["questions"][0]["qid"], "q-valid-1")
            self.assertEqual(len(qv["questions"][0]["fingerprint"]), 16)
            self.assertEqual(qv["violations"], [])
            # Print for V-06 visibility
            print("PRINTED_ATTEMPT_QUESTIONS_VERDICT:", qv)

    def test_e06_isolated_review_valid(self) -> None:
        """Scripted isolated review turn with valid question ends with valid questions_verdict."""
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            repo = _create_test_repo(tmp_path)
            plan_file = _create_plan_file(repo, "rev001")
            fake_bin = _make_fake_agent_script(tmp_path)

            run_dir = repo / ".aw" / "records" / "runs" / "run-e06-rev"
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
            (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

            outcome_payload = {
                "disposition": "executed",
                "defect_report": {"state": "none-found", "findings": []},
                "questions": [
                    {
                        "question_id": "q-rev-1",
                        "text": "Review question on architectural boundary?",
                        "artifact_id6": "rev001",
                        "gates_verdict": False,
                        "evidence": ["boundary diagram"],
                    }
                ],
                "pushed": False,
            }

            item: dict[str, Any] = {
                "id6": "rev001",
                "setid": "testset",
                "position": 1,
                "action": "review",
                "review_handler": "plan-review",
                "status": "queued",
                "configured_file": str(plan_file),
                "attempts": [],
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-e06-rev",
                "queue": [item],
                "options": {
                    "no_verify": True,
                    "validate": False,
                    "self_finalize": False,
                    "isolate_review": True,
                    "output_mode": "quiet",
                    "opencode": str(fake_bin),
                },
            }

            with mock.patch.dict(
                os.environ, {"FAKE_PAYLOAD_JSON": json.dumps(outcome_payload)}
            ), coordinator_role():
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(len(item["attempts"]), 1)
            attempt = item["attempts"][0]
            qv = attempt.get("questions_verdict")
            self.assertIsNotNone(qv)
            self.assertEqual(qv["verdict"], "valid")
            self.assertEqual(len(qv["questions"]), 1)
            self.assertEqual(qv["questions"][0]["qid"], "q-rev-1")

    def test_e06_malformed_event_and_log(self) -> None:
        """Malformed question entry yields questions-malformed event in events.jsonl and yellow line on stderr."""
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            repo = _create_test_repo(tmp_path)
            plan_file = _create_plan_file(repo, "mal001")
            fake_bin = _make_fake_agent_script(tmp_path)

            run_dir = repo / ".aw" / "records" / "runs" / "run-e06-mal"
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
            (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

            # Missing text and invalid artifact_id6
            outcome_payload = {
                "disposition": "executed",
                "defect_report": {"state": "none-found", "findings": []},
                "questions": [
                    {
                        "question_id": "q-bad",
                        "artifact_id6": "wrong6",
                        "gates_verdict": True,
                        "evidence": ["ev"],
                    }
                ],
                "pushed": False,
            }

            item: dict[str, Any] = {
                "id6": "mal001",
                "setid": "testset",
                "position": 1,
                "action": "execute",
                "status": "queued",
                "configured_file": str(plan_file),
                "attempts": [],
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-e06-mal",
                "queue": [item],
                "options": {
                    "no_verify": True,
                    "validate": False,
                    "self_finalize": False,
                    "output_mode": "quiet",
                    "opencode": str(fake_bin),
                },
            }

            stderr_buf = io.StringIO()
            with mock.patch.dict(
                os.environ, {"FAKE_PAYLOAD_JSON": json.dumps(outcome_payload)}
            ), mock.patch("sys.stderr", stderr_buf), coordinator_role():
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            attempt = item["attempts"][0]
            qv = attempt.get("questions_verdict")
            self.assertIsNotNone(qv)
            self.assertEqual(qv["verdict"], "malformed")
            self.assertTrue(len(qv["violations"]) >= 1)

            # Check events.jsonl
            events_file = run_dir / "events.jsonl"
            self.assertTrue(events_file.is_file())
            events = [
                json.loads(line)
                for line in events_file.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            mal_events = [e for e in events if e.get("event") == "questions-malformed"]
            self.assertEqual(len(mal_events), 1)
            self.assertEqual(mal_events[0]["id6"], "mal001")
            self.assertEqual(mal_events[0]["attempt"], 1)
            self.assertEqual(mal_events[0]["violations"], qv["violations"])
            print("PRINTED_QUESTIONS_MALFORMED_EVENT:", mal_events[0])

            # Check stderr output
            stderr_text = stderr_buf.getvalue()
            self.assertIn("questions malformed", stderr_text)

    def test_e06_stale_outcome_retry_recorded_absent(self) -> None:
        """Retry attempt that writes no new outcome records questions_verdict as absent."""
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            repo = _create_test_repo(tmp_path)
            plan_file = _create_plan_file(repo, "stl001")
            fake_bin = _make_fake_agent_script(tmp_path)

            run_dir = repo / ".aw" / "records" / "runs" / "run-e06-stale"
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
            (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

            outcome_payload = {
                "disposition": "partial",
                "defect_report": {"state": "none-found", "findings": []},
                "questions": [
                    {
                        "question_id": "q-first",
                        "text": "First attempt question?",
                        "artifact_id6": "stl001",
                        "gates_verdict": True,
                        "evidence": ["ev"],
                    }
                ],
                "pushed": False,
            }

            item: dict[str, Any] = {
                "id6": "stl001",
                "setid": "testset",
                "position": 1,
                "action": "execute",
                "status": "queued",
                "configured_file": str(plan_file),
                "attempts": [],
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-e06-stale",
                "queue": [item],
                "options": {
                    "no_verify": True,
                    "validate": False,
                    "self_finalize": False,
                    "output_mode": "quiet",
                    "opencode": str(fake_bin),
                },
            }

            # Seed pre-existing outcome file from prior attempt
            outcome_path = run_dir / "outcomes" / "01-stl001.json"
            outcome_path.write_text(json.dumps(outcome_payload), encoding="utf-8")

            # Retry turn does NOT touch or write outcome
            with mock.patch.dict(
                os.environ, {"FAKE_PAYLOAD_JSON": "__SUPPRESS_OUTCOME__"}
            ), coordinator_role():
                oc_runipd.execute_item(run_dir, state, item, recovery=True)

            self.assertEqual(len(item["attempts"]), 1)
            attempt = item["attempts"][0]
            qv = attempt.get("questions_verdict")
            self.assertIsNotNone(qv)
            self.assertEqual(qv["verdict"], "absent")


class TestA30CarrierSeparation(unittest.TestCase):
    """A30: Carrier separation between AW_MISSING_INPUT token and questions[] array."""

    def test_a30_carrier_separation_missing_input_token_not_question(self) -> None:
        """Worker emitting AW_MISSING_INPUT token with no questions yields no question verdict."""
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            repo = _create_test_repo(tmp_path)
            plan_file = _create_plan_file(repo, "mis001")
            fake_bin = _make_fake_agent_script(tmp_path)

            run_dir = repo / ".aw" / "records" / "runs" / "run-a30-token"
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
            (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

            missing_token = lane_containment.format_missing_input_token(
                "missing/config.yaml", "required for deployment"
            )

            outcome_payload = {
                "disposition": "partial",
                "defect_report": {"state": "none-found", "findings": []},
                "pushed": False,
            }

            item: dict[str, Any] = {
                "id6": "mis001",
                "setid": "testset",
                "position": 1,
                "action": "execute",
                "status": "queued",
                "configured_file": str(plan_file),
                "attempts": [],
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-a30-token",
                "queue": [item],
                "options": {
                    "no_verify": True,
                    "validate": False,
                    "self_finalize": False,
                    "output_mode": "quiet",
                    "opencode": str(fake_bin),
                },
            }

            with mock.patch.dict(
                os.environ,
                {
                    "FAKE_PAYLOAD_JSON": json.dumps(outcome_payload),
                    "FAKE_EMIT_TOKEN": missing_token,
                },
            ), coordinator_role():
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            attempt = item["attempts"][0]
            qv = attempt.get("questions_verdict")
            self.assertIsNotNone(qv)
            self.assertEqual(qv["verdict"], "absent")
            # Missing input path handled the token
            self.assertTrue(attempt.get("lane_paused_for_missing_input"))
            refusals = attempt.get("missing_input_refusals", [])
            self.assertEqual(len(refusals), 1)
            self.assertEqual(refusals[0]["path"], "missing/config.yaml")

    def test_a30_carrier_separation_question_containing_token_not_missing_input(
        self,
    ) -> None:
        """Valid question entry whose text contains AW_MISSING_INPUT is not treated as missing input."""
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            repo = _create_test_repo(tmp_path)
            plan_file = _create_plan_file(repo, "qnt001")
            fake_bin = _make_fake_agent_script(tmp_path)

            run_dir = repo / ".aw" / "records" / "runs" / "run-a30-qtoken"
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
            (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

            token_in_text = "AW_MISSING_INPUT:some/path:how should this be handled?"

            outcome_payload = {
                "disposition": "executed",
                "defect_report": {"state": "none-found", "findings": []},
                "questions": [
                    {
                        "question_id": "q-text-token",
                        "text": token_in_text,
                        "artifact_id6": "qnt001",
                        "gates_verdict": True,
                        "evidence": ["ev"],
                    }
                ],
                "pushed": False,
            }

            item: dict[str, Any] = {
                "id6": "qnt001",
                "setid": "testset",
                "position": 1,
                "action": "execute",
                "status": "queued",
                "configured_file": str(plan_file),
                "attempts": [],
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-a30-qtoken",
                "queue": [item],
                "options": {
                    "no_verify": True,
                    "validate": False,
                    "self_finalize": False,
                    "output_mode": "quiet",
                    "opencode": str(fake_bin),
                },
            }

            with mock.patch.dict(
                os.environ,
                {"FAKE_PAYLOAD_JSON": json.dumps(outcome_payload)},
            ), coordinator_role():
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            attempt = item["attempts"][0]
            qv = attempt.get("questions_verdict")
            self.assertIsNotNone(qv)
            self.assertEqual(qv["verdict"], "valid")
            self.assertEqual(len(qv["questions"]), 1)
            self.assertEqual(qv["questions"][0]["subject_and_purpose"], token_in_text)
            # Not handled as a missing input report
            self.assertFalse(attempt.get("lane_paused_for_missing_input", False))
            self.assertFalse(attempt.get("missing_input_refusals", []))

    def test_askme_composition_fields_validated_and_prompted(self) -> None:
        """v2 askme composition fields (options[{label,description}], recommendation object, uncertainty) validate cleanly and schema literal exposes v2."""
        good_q: dict[str, Any] = {
            "schema": "aw.question/v2",
            "qid": "Q1",
            "artifact_id": "ask001",
            "set_id": "runneroq",
            "question_kind": "choice",
            "subject_and_purpose": "The cache cleaner deletes expired files on startup. Should it also delete files with unreadable timestamps?",
            "blocking": True,
            "evidence": ["cache_cleaner.py: currently skips unreadable mtimes"],
            "options": [
                {
                    "label": "Skip unreadable files",
                    "description": "Preserves potentially valid files at the cost of manual cleanup.",
                },
                {
                    "label": "Delete unreadable files",
                    "description": "Keeps cache bounded, but risks deleting a file on transient stat error.",
                },
            ],
            "recommendation": {
                "option": "Skip unreadable files",
                "reason": "Transient filesystem errors should never cause data loss.",
                "strength": "strong",
            },
            "uncertainty": "Frequency of unreadable mtime entries on NFS mounts is unmeasured.",
        }
        v = runner_shared.validate_questions({"questions": [good_q]}, item_id6="ask001")
        self.assertEqual(v.verdict, runner_shared.QUESTIONS_VERDICT_VALID, v.violations)
        q_out = v.questions[0]
        self.assertEqual(q_out["options"], good_q["options"])
        self.assertEqual(q_out["recommendation"], good_q["recommendation"])
        self.assertEqual(q_out["recommendation_strength"], "strong")
        self.assertEqual(q_out["uncertainty"], good_q["uncertainty"])

        bad_strength = dict(
            good_q,
            recommendation=dict(good_q["recommendation"], strength="super-duper"),
        )
        v_bad = runner_shared.validate_questions(
            {"questions": [bad_strength]}, item_id6="ask001"
        )
        self.assertTrue(v_bad.is_malformed)
        self.assertIn("recommendation.strength", v_bad.violations[0])

        bad_missing_desc = dict(
            good_q,
            options=[
                {"label": "Skip unreadable files"},
                {"label": "Delete unreadable files", "description": "Deletes files."},
            ],
        )
        v_bad_det = runner_shared.validate_questions(
            {"questions": [bad_missing_desc]}, item_id6="ask001"
        )
        self.assertTrue(v_bad_det.is_malformed)
        self.assertIn("options[0].description", v_bad_det.violations[0])

        schema_lit = runner_shared.questions_schema_literal("ask001")
        self.assertIn('"schema": "aw.question/v2"', schema_lit)
        self.assertIn('"subject_and_purpose"', schema_lit)
        self.assertIn('"blocking"', schema_lit)
        self.assertIn('"clarifies_question_id": null', schema_lit)
        self.assertIn("recommendation_absence_reason", schema_lit)
        self.assertIn("uncertainty", schema_lit)
        self.assertNotIn("option_details", schema_lit)
        self.assertNotIn("gates_verdict", schema_lit)

        linked_q = dict(
            good_q,
            qid="q-clarify",
            clarifies_question_id="01-ask001-a1-q-orig",
        )
        v_linked = runner_shared.validate_questions(
            {"questions": [linked_q]}, item_id6="ask001"
        )
        self.assertTrue(
            v_linked.is_valid,
            f"expected valid linked question, got {v_linked.violations}",
        )
        self.assertEqual(
            v_linked.questions[0].get("clarifies_question_id"),
            "01-ask001-a1-q-orig",
        )

    def test_e06_malformed_question_reask_repairs_and_parks(self) -> None:
        """One-shot questions-reask repairs a malformed gating question and parks cleanly as awaiting-human."""
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            repo = _create_test_repo(tmp_path)
            plan_file = _create_plan_file(repo, "rsk001")
            call_counter = tmp_path / "calls.txt"
            from tests import support

            fake_bin = support.make_fake_executable(
                tmp_path / "fake_reask_agent",
                f"""#!/usr/bin/env python3
import json, re, sys
from pathlib import Path

prompt_text = ""
for arg in sys.argv[1:]:
    if "Required JSON outcome:" in arg or "WHAT WAS WRONG:" in arg:
        prompt_text = arg
        break
    if Path(arg).is_file():
        try:
            content = Path(arg).read_text(encoding="utf-8")
            if "Required JSON outcome:" in content or "WHAT WAS WRONG:" in content:
                prompt_text = content
                break
        except Exception:
            pass

if not prompt_text:
    sys.exit(0)

counter = Path({str(call_counter)!r})
n = int(counter.read_text().strip()) + 1 if counter.is_file() else 1
counter.write_text(str(n))

print(json.dumps({{"event": "init", "conversation_id": "ses-reask-1", "init": {{"model": "test-model"}}}}), flush=True)
print(json.dumps({{"type": "text", "sessionID": "ses-reask-1", "part": {{"text": "working"}}}}), flush=True)

outcome_path = Path({str(repo / ".aw" / "records" / "runs" / "run-reask" / "outcomes" / "01-rsk001.json")!r})
outcome_path.parent.mkdir(parents=True, exist_ok=True)
if "WHAT WAS WRONG:" not in prompt_text:
    payload = {{
        "disposition": "executed",
        "defect_report": {{"state": "none-found", "findings": []}},
        "questions": [{{
            "question_id": "q-too-long",
            "text": "x" * ({runner_shared.QUESTION_TEXT_MAX_LENGTH} + 50),
            "artifact_id6": "rsk001",
            "gates_verdict": True,
            "evidence": ["ev1"],
        }}],
        "pushed": False,
    }}
else:
    payload = {{
        "disposition": "executed",
        "defect_report": {{"state": "none-found", "findings": []}},
        "questions": [{{
            "question_id": "q-too-long",
            "text": "Shortened question after re-ask?",
            "artifact_id6": "rsk001",
            "gates_verdict": True,
            "evidence": ["ev1"],
        }}],
        "pushed": False,
    }}
outcome_path.write_text(json.dumps(payload), encoding="utf-8")
sys.exit(0)
""",
            )

            run_dir = repo / ".aw" / "records" / "runs" / "run-reask"
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
            (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

            item: dict[str, Any] = {
                "id6": "rsk001",
                "setid": "testset",
                "position": 1,
                "action": "execute",
                "status": "queued",
                "configured_file": str(plan_file),
                "attempts": [],
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-reask",
                "queue": [item],
                "options": {
                    "no_verify": True,
                    "validate": False,
                    "self_finalize": False,
                    "output_mode": "quiet",
                    "opencode": str(fake_bin),
                },
            }

            with coordinator_role():
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(item["status"], runner_shared.AWAITING_HUMAN_STATUS)
            attempt = item["attempts"][0]
            self.assertTrue(attempt.get("questions_reasked"))
            self.assertEqual(attempt["questions_verdict"]["verdict"], "valid")
            self.assertEqual(
                attempt["questions"][0]["subject_and_purpose"],
                "Shortened question after re-ask?",
            )
            events = [
                json.loads(line)
                for line in (run_dir / "events.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
                if line.strip()
            ]
            reask_events = [
                e for e in events if e.get("event") == "questions-reask-finished"
            ]
            self.assertEqual(len(reask_events), 1)
            self.assertEqual(reask_events[0]["after_verdict"], "valid")

    def test_e06_review_malformed_gating_question_fails_gate_and_parks_instead_of_merging(
        self,
    ) -> None:
        """Unrepaired malformed gating question on a review sweep lane fails-gate and parks cleanly instead of falling through to integration / fail-merge."""
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            repo = _create_test_repo(tmp_path)
            plan_file = _create_plan_file(repo, "rml001", status="to-review")
            fake_bin = _make_fake_agent_script(tmp_path)

            run_dir = repo / ".aw" / "records" / "runs" / "run-rev-mal"
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
            (run_dir / "prompts").mkdir(parents=True, exist_ok=True)

            # Still over QUESTION_TEXT_MAX_LENGTH even on re-ask
            outcome_payload = {
                "disposition": "reviewed",
                "defect_report": {"state": "none-found", "findings": []},
                "questions": [
                    {
                        "question_id": "q-overlong",
                        "text": "y" * (runner_shared.QUESTION_TEXT_MAX_LENGTH + 100),
                        "artifact_id6": "rml001",
                        "gates_verdict": True,
                        "evidence": ["ev1"],
                    }
                ],
                "pushed": False,
            }

            item: dict[str, Any] = {
                "id6": "rml001",
                "setid": "testset",
                "position": 1,
                "action": "review",
                "status": "queued",
                "configured_file": str(plan_file),
                "attempts": [],
            }
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-rev-mal",
                "queue": [item],
                "options": {
                    "no_verify": True,
                    "validate": False,
                    "self_finalize": False,
                    "isolate_review": True,
                    "output_mode": "quiet",
                    "opencode": str(fake_bin),
                },
            }

            main_head_before = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=repo, text=True
            ).strip()

            with mock.patch.dict(
                os.environ, {"FAKE_PAYLOAD_JSON": json.dumps(outcome_payload)}
            ), coordinator_role():
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            main_head_after = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=repo, text=True
            ).strip()
            self.assertEqual(main_head_before, main_head_after)
            self.assertEqual(item["status"], "fail-gate")
            refusal = runner_shared.refusal_of_item(item)
            self.assertIsNotNone(refusal)
            assert refusal is not None
            self.assertEqual(refusal.code, "questions-malformed")
            self.assertEqual(
                item.get("preserved_branch"), "aw/parked/run-rev-mal/rml001"
            )
            self.assertIn(
                "questions-malformed", item.get("preserved_retention_reasons") or []
            )
            events = [
                json.loads(line)
                for line in (run_dir / "events.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
                if line.strip()
            ]
            event_names = [e.get("event") for e in events]
            self.assertNotIn("review-lane-integrated", event_names)
            self.assertNotIn("review-lane-not-integrated", event_names)

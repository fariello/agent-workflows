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

"""Behavioral tests for ``agent_workflows/question_schema.py`` (spec 95cah-bic45 R-02, AC-01).

Covers:
1. Question payload field presence, types, scopes (artifact/worker/run), run-envelope preservation,
   and ``option_labels`` (E-01 / V-01).
2. Cross-field rules (choice vs free_text, options bounds, recommendation pairing, uncertainty
   normalization, evidence pairing), optional governance fields, and ANSI/control-character safety
   across all R-02 text fields (E-02 / V-02).
3. Status-aware resolution validation (resolved/deferred/open/stale, UTC timestamp parsing, user
   default reason vs evidence citation refusal, ANSI/control checks) (E-03 / V-03).
4. Lossless v1-to-v2 normalization and v1/v2 fingerprint parity (E-04 / V-04).
"""

from __future__ import annotations

import copy
from typing import Any

import pytest

from agent_workflows import question_inbox, question_schema


def _base_choice_payload(**overrides: Any) -> dict[str, Any]:
    """Return a complete, valid ``choice`` payload for ``scope='artifact'``."""
    payload: dict[str, Any] = {
        "schema": "aw.question/v2",
        "qid": "OQ-01",
        "artifact_id": "26mew-ziv99",
        "set_id": "runneroq",
        "question_kind": "choice",
        "subject_and_purpose": (
            "This plan defines the shared question validator. Decide whether to keep strict defaults."
        ),
        "evidence": ["Spec 95cah-bic45 R-02 defines the v2 schema."],
        "options": [
            {
                "label": "Strict defaults",
                "description": "Reject missing required keys and report every failing field path.",
            },
            {
                "label": "Lenient defaults",
                "description": "Synthesize placeholder values when callers omit required fields.",
            },
        ],
        "recommendation": {
            "option": 1,
            "reason": "Strict defaults prevent silent schema drift across callers.",
            "strength": "strong",
        },
        "recommendation_strength": "strong",
        "uncertainty": "Future hosts might request extra envelope fields.",
        "blocking": True,
        "allow_free_text": True,
    }
    payload.update(overrides)
    return payload


def _base_free_text_payload(**overrides: Any) -> dict[str, Any]:
    """Return a complete, valid ``free_text`` payload for ``scope='artifact'``."""
    payload: dict[str, Any] = {
        "schema": "aw.question/v2",
        "qid": "OQ-02",
        "artifact_id": "26mew-ziv99",
        "set_id": "",
        "question_kind": "free_text",
        "subject_and_purpose": (
            "Provide the preferred display label for the standalone migration report."
        ),
        "evidence": [],
        "evidence_none_reason": "No prior naming decision exists in the repository.",
        "options": [],
        "recommendation": None,
        "recommendation_strength": "none",
        "recommendation_absence_reason": "The label is a free-form operator preference.",
        "uncertainty": None,
        "blocking": False,
        "allow_free_text": True,
    }
    payload.update(overrides)
    return payload


def _base_resolved_payload(**overrides: Any) -> dict[str, Any]:
    """Return a complete, valid ``status='resolved'`` resolution payload."""
    payload: dict[str, Any] = {
        "status": "resolved",
        "answer": "Strict defaults",
        "reason": "Matches operator policy.",
        "resolved_by": "user",
        "resolution_source": "cli",
        "resolved_at": "2026-12-06T19:00:00Z",
    }
    payload.update(overrides)
    return payload


def _assert_table_empty(failures: list[str], total: int, summary: str) -> None:
    if failures:
        joined = "\n".join(failures)
        pytest.fail(f"{len(failures)}/{total} rows failed ({summary}):\n{joined}")


# --------------------------------------------------------------------------------------
# E-01 / V-01: Valid payloads, scope errors, required fields, QID scopes, run envelope
# --------------------------------------------------------------------------------------


def test_validate_question_v2_invalid_scope_raises_value_error() -> None:
    """Separate from tables because it asserts an immediate ValueError exception."""
    with pytest.raises(ValueError, match="scope"):
        question_schema.validate_question_v2(_base_choice_payload(), scope="invalid")


def test_validate_question_v2_valid_choice_and_defaults() -> None:
    """Separate from tables because it verifies normalized defaults and clean copy equality."""
    raw = _base_choice_payload()
    del raw["question_kind"]
    del raw["allow_free_text"]
    del raw["recommendation_strength"]
    raw["recommendation"] = {
        "option": "Strict defaults",
        "reason": "String label match should resolve cleanly.",
        "strength": "medium",
    }
    verdict = question_schema.validate_question_v2(raw, scope="artifact")
    assert verdict.ok is True
    assert verdict.violations == ()
    assert verdict.clean is not None
    assert verdict.clean["question_kind"] == "choice"
    assert verdict.clean["allow_free_text"] is True
    assert verdict.clean["recommendation_strength"] == "medium"
    assert verdict.clean["recommendation"]["option"] == "Strict defaults"


def test_validate_question_v2_non_mapping_payloads_fail_closed() -> None:
    rows: list[tuple[str, Any, str]] = [
        ("none", None, "None payload must fail closed without raising"),
        ("string", "not-a-dict", "String payload must fail closed without raising"),
        ("integer", 42, "Integer payload must fail closed without raising"),
        (
            "list",
            [{"schema": "aw.question/v2"}],
            "List payload must fail closed without raising",
        ),
    ]
    failures: list[str] = []
    for case, payload, why in rows:
        verdict = question_schema.validate_question_v2(payload, scope="artifact")
        if (
            verdict.ok
            or verdict.clean is not None
            or not any("payload" in v for v in verdict.violations)
        ):
            failures.append(
                f"[{case}] got ok={verdict.ok}, clean={verdict.clean!r}, "
                f"violations={verdict.violations!r}; this row exists because: {why}"
            )
    _assert_table_empty(failures, len(rows), "non-mapping payloads must fail closed")


def test_validate_question_v2_missing_and_malformed_required_fields() -> None:
    def _without(key: str) -> dict[str, Any]:
        d = _base_choice_payload()
        del d[key]
        return d

    rows: list[tuple[str, dict[str, Any], str, str]] = [
        ("missing_schema", _without("schema"), "schema", "schema is mandatory"),
        (
            "wrong_schema_v1",
            _base_choice_payload(schema="aw.question/v1"),
            "schema",
            "only aw.question/v2 is accepted",
        ),
        ("missing_qid", _without("qid"), "qid", "qid is mandatory"),
        (
            "missing_artifact_id",
            _without("artifact_id"),
            "artifact_id",
            "artifact_id is mandatory",
        ),
        (
            "bad_artifact_id",
            _base_choice_payload(artifact_id="not-valid"),
            "artifact_id",
            "artifact_id must match id6 or id10",
        ),
        (
            "artifact_id_trailing_newline",
            _base_choice_payload(artifact_id="26mew-ziv99\n"),
            "artifact_id",
            "artifact_id rejects trailing newline",
        ),
        (
            "missing_set_id",
            _without("set_id"),
            "set_id",
            "set_id is mandatory (empty string when standalone)",
        ),
        (
            "non_str_set_id",
            _base_choice_payload(set_id=123),
            "set_id",
            "set_id must be a string",
        ),
        (
            "missing_subject",
            _without("subject_and_purpose"),
            "subject_and_purpose",
            "subject_and_purpose is mandatory",
        ),
        (
            "blank_subject",
            _base_choice_payload(subject_and_purpose="   \n\t  "),
            "subject_and_purpose",
            "subject_and_purpose must be non-empty",
        ),
        (
            "overlong_subject",
            _base_choice_payload(subject_and_purpose="x" * 2001),
            "subject_and_purpose",
            "subject_and_purpose max length is 2000",
        ),
        ("missing_blocking", _without("blocking"), "blocking", "blocking is mandatory"),
        (
            "non_bool_blocking_int",
            _base_choice_payload(blocking=1),
            "blocking",
            "blocking must be a strict bool, not int",
        ),
        (
            "non_bool_blocking_str",
            _base_choice_payload(blocking="true"),
            "blocking",
            "blocking must be a strict bool, not string",
        ),
        (
            "non_bool_allow_free_text",
            _base_choice_payload(allow_free_text="yes"),
            "allow_free_text",
            "allow_free_text must be a bool",
        ),
        (
            "bad_question_kind",
            _base_choice_payload(question_kind="boolean"),
            "question_kind",
            "question_kind is a closed enum",
        ),
        (
            "null_question_kind",
            _base_choice_payload(question_kind=None),
            "question_kind",
            "explicit null question_kind is invalid",
        ),
        ("missing_evidence", _without("evidence"), "evidence", "evidence is mandatory"),
        ("missing_options", _without("options"), "options", "options is mandatory"),
        (
            "missing_recommendation",
            _without("recommendation"),
            "recommendation",
            "recommendation is mandatory (object or null)",
        ),
    ]
    failures: list[str] = []
    for case, payload, expected_field, why in rows:
        verdict = question_schema.validate_question_v2(payload, scope="artifact")
        if (
            verdict.ok
            or verdict.clean is not None
            or not any(expected_field in v for v in verdict.violations)
        ):
            failures.append(
                f"[{case}] expected refusal naming {expected_field!r}, got ok={verdict.ok}, "
                f"violations={verdict.violations!r}; this row exists because: {why}"
            )
    _assert_table_empty(failures, len(rows), "required field and basic type checks")


def test_validate_question_v2_qid_scopes_and_trailing_newline() -> None:
    rows: list[tuple[str, str, Any, bool, str]] = [
        ("artifact_oq_01", "artifact", "OQ-01", True, "standard artifact OQ-NN id"),
        ("artifact_oq_123", "artifact", "OQ-123", True, "multi-digit artifact OQ id"),
        (
            "artifact_slug",
            "artifact",
            "cache_size.v2",
            True,
            "concise slug artifact qid",
        ),
        (
            "artifact_trailing_nl",
            "artifact",
            "OQ-01\n",
            False,
            "artifact qid must reject trailing newline",
        ),
        (
            "artifact_leading_dash",
            "artifact",
            "-bad",
            False,
            "artifact slug qid must start with alphanumeric",
        ),
        (
            "artifact_single_char",
            "artifact",
            "q",
            False,
            "artifact slug qid requires length >= 2",
        ),
        (
            "artifact_too_long",
            "artifact",
            "a" * 41,
            False,
            "artifact slug qid caps at 40 chars",
        ),
        ("worker_short", "worker", "q1", True, "worker local qid accepts short ids"),
        (
            "worker_single_char",
            "worker",
            "q",
            True,
            "worker local qid accepts 1 char per _QUESTION_ID_RE",
        ),
        ("worker_max_40", "worker", "a" * 40, True, "worker local qid allows 40 chars"),
        (
            "worker_trailing_nl",
            "worker",
            "q1\n",
            False,
            "worker qid must reject trailing newline",
        ),
        ("worker_too_long", "worker", "a" * 41, False, "worker qid refuses > 40 chars"),
        ("worker_slash", "worker", "a/b", False, "worker qid refuses path separators"),
        (
            "run_id10",
            "run",
            "01-26mew-ziv99-a1-q1",
            True,
            "run qid with canonical id10",
        ),
        ("run_id6", "run", "04-abc123-a2-cache_size", True, "run qid with legacy id6"),
        (
            "run_trailing_nl",
            "run",
            "01-26mew-ziv99-a1-q1\n",
            False,
            "run qid must reject trailing newline",
        ),
        (
            "run_artifact_only",
            "run",
            "OQ-01",
            False,
            "run scope refuses unscoped artifact qid",
        ),
        (
            "run_single_digit_pos",
            "run",
            "1-26mew-ziv99-a1-q1",
            False,
            "run qid requires >= 2 position digits",
        ),
    ]
    failures: list[str] = []
    for case, scope, qid, expected_ok, why in rows:
        verdict = question_schema.validate_question_v2(
            _base_choice_payload(qid=qid), scope=scope
        )
        if verdict.ok is not expected_ok:
            failures.append(
                f"[{case}] scope={scope!r} qid={qid!r}: expected ok={expected_ok}, "
                f"got ok={verdict.ok} violations={verdict.violations!r}; this row exists because: {why}"
            )
        if not expected_ok and not any("qid" in v for v in verdict.violations):
            failures.append(
                f"[{case}] refusal did not name 'qid': {verdict.violations!r}; this row exists because: {why}"
            )
    _assert_table_empty(failures, len(rows), "scoped QID grammar")


def test_validate_question_v2_allow_free_text_scope_rules() -> None:
    """Worker scope enforces allow_free_text: true (or omitted) while run and artifact scopes keep accepting false."""
    omit = object()
    scope_qids = {
        "worker": "q1",
        "artifact": "OQ-01",
        "run": "01-26mew-ziv99-a1-q1",
    }
    rows: list[tuple[str, str, Any, bool, Any, str, str]] = [
        (
            "worker_true",
            "worker",
            True,
            True,
            True,
            "",
            "worker scope accepts explicit allow_free_text=True",
        ),
        (
            "worker_omitted_defaults_true",
            "worker",
            omit,
            True,
            True,
            "",
            "worker scope defaults omitted allow_free_text to True",
        ),
        (
            "worker_false_rejected",
            "worker",
            False,
            False,
            None,
            "allow_free_text",
            "worker scope rejects allow_free_text=False (backlog 14maq-vav20 R3.2)",
        ),
        (
            "worker_none_rejected",
            "worker",
            None,
            False,
            None,
            "allow_free_text",
            "worker scope rejects None as non-boolean allow_free_text",
        ),
        (
            "worker_str_rejected",
            "worker",
            "true",
            False,
            None,
            "allow_free_text",
            "worker scope rejects string allow_free_text as non-boolean",
        ),
        (
            "worker_int_zero_rejected",
            "worker",
            0,
            False,
            None,
            "allow_free_text",
            "worker scope rejects int 0 allow_free_text as non-boolean",
        ),
        (
            "run_false_accepted",
            "run",
            False,
            True,
            False,
            "",
            "run scope keeps accepting allow_free_text=False for historical run compatibility",
        ),
        (
            "run_true_accepted",
            "run",
            True,
            True,
            True,
            "",
            "run scope accepts allow_free_text=True",
        ),
        (
            "artifact_false_accepted",
            "artifact",
            False,
            True,
            False,
            "",
            "artifact scope keeps accepting allow_free_text=False for low-level artifact compatibility",
        ),
        (
            "artifact_omitted_defaults_true",
            "artifact",
            omit,
            True,
            True,
            "",
            "artifact scope defaults omitted allow_free_text to True",
        ),
    ]
    failures: list[str] = []
    for (
        case,
        scope,
        raw_allow_free_text,
        expected_ok,
        expected_clean_val,
        expected_needle,
        why,
    ) in rows:
        payload = _base_choice_payload(qid=scope_qids[scope])
        if raw_allow_free_text is omit:
            del payload["allow_free_text"]
        else:
            payload["allow_free_text"] = raw_allow_free_text

        verdict = question_schema.validate_question_v2(payload, scope=scope)
        if verdict.ok is not expected_ok:
            failures.append(
                f"[{case}] scope={scope!r} allow_free_text={raw_allow_free_text!r}: "
                f"expected ok={expected_ok}, got ok={verdict.ok} violations={verdict.violations!r}; "
                f"this row exists because: {why}"
            )
            continue
        if expected_ok:
            if (
                verdict.clean is None
                or verdict.clean.get("allow_free_text") is not expected_clean_val
            ):
                failures.append(
                    f"[{case}] expected clean['allow_free_text']={expected_clean_val!r}, "
                    f"got {verdict.clean!r}; this row exists because: {why}"
                )
        else:
            if verdict.clean is not None:
                failures.append(
                    f"[{case}] expected clean=None on refusal, got {verdict.clean!r}; "
                    f"this row exists because: {why}"
                )
            if expected_needle and not any(
                expected_needle in v for v in verdict.violations
            ):
                failures.append(
                    f"[{case}] expected violation naming {expected_needle!r}, "
                    f"got {verdict.violations!r}; this row exists because: {why}"
                )
    _assert_table_empty(failures, len(rows), "allow_free_text scope enforcement")


def test_validate_question_v2_run_envelope_preservation_and_unknown_keys() -> None:
    """Separate from tables because it compares clean keys across run vs artifact/worker scopes."""
    envelope = {
        "question_id": "01-26mew-ziv99-a1-q1",
        "run_id": "run-20261206T192153Z-1",
        "artifact_path": ".aw/records/plans/pending/sample.ipd.md",
        "artifact_hash": "deadbeef" * 8,
        "fingerprint": "0123456789abcdef",
        "status": "open",
        "action": "execute",
        "created_at": "2026-12-06T19:00:00+00:00",
        "oq_id": "OQ-01",
        "format": "v2",
    }
    run_payload = _base_choice_payload(
        qid="01-26mew-ziv99-a1-q1",
        extra_unknown="drop-me",
        **envelope,
    )
    run_verdict = question_schema.validate_question_v2(run_payload, scope="run")
    assert run_verdict.ok is True
    assert run_verdict.clean is not None
    for key, val in envelope.items():
        assert run_verdict.clean[key] == val
    assert "extra_unknown" not in run_verdict.clean

    art_payload = _base_choice_payload(extra_unknown="drop-me", run_id="should-omit")
    art_verdict = question_schema.validate_question_v2(art_payload, scope="artifact")
    assert art_verdict.ok is True
    assert art_verdict.clean is not None
    assert "extra_unknown" not in art_verdict.clean
    assert "run_id" not in art_verdict.clean


def test_option_labels_supports_v2_v1_and_absent() -> None:
    rows: list[tuple[str, Any, list[str], str]] = [
        (
            "v2_objects",
            {
                "options": [
                    {"label": "Alpha", "description": "A"},
                    {"label": "Beta", "description": "B"},
                ]
            },
            ["Alpha", "Beta"],
            "extracts labels from v2 option dicts",
        ),
        (
            "v1_strings",
            {"options": ["Alpha", "Beta"]},
            ["Alpha", "Beta"],
            "passes through v1 string options",
        ),
        ("empty_list", {"options": []}, [], "empty option list returns empty list"),
        ("none_options", {"options": None}, [], "None options returns empty list"),
        ("missing_options", {}, [], "missing options returns empty list"),
        ("non_mapping", "invalid", [], "non-mapping record returns empty list safely"),
    ]
    failures: list[str] = []
    for case, record, expected, why in rows:
        actual = question_schema.option_labels(record)
        if actual != expected:
            failures.append(
                f"[{case}] expected {expected!r}, got {actual!r}; this row exists because: {why}"
            )
    _assert_table_empty(failures, len(rows), "option_labels extraction")


# --------------------------------------------------------------------------------------
# E-02 / V-02: Cross-field rules, governance fields, ANSI & control-character safety
# --------------------------------------------------------------------------------------


def test_validate_question_v2_cross_field_rules() -> None:
    eight_opts = [
        {"label": f"Opt {i}", "description": f"Desc {i}"} for i in range(1, 9)
    ]
    nine_opts = [
        {"label": f"Opt {i}", "description": f"Desc {i}"} for i in range(1, 10)
    ]

    rows: list[tuple[str, dict[str, Any], bool, str, str]] = [
        (
            "valid_free_text",
            _base_free_text_payload(),
            True,
            "",
            "valid free_text payload with empty evidence and null rec",
        ),
        (
            "valid_choice_8_options",
            _base_choice_payload(
                options=eight_opts,
                recommendation={"option": 8, "reason": "Best.", "strength": "weak"},
                recommendation_strength="weak",
            ),
            True,
            "",
            "8 options is the upper bound for choice",
        ),
        (
            "valid_choice_null_rec",
            _base_choice_payload(
                recommendation=None,
                recommendation_strength="none",
                recommendation_absence_reason="Both choices have equal trade-offs.",
            ),
            True,
            "",
            "choice question may have null recommendation with strength='none' and absence reason",
        ),
        (
            "choice_1_option_refused",
            _base_choice_payload(options=[{"label": "Only", "description": "One"}]),
            False,
            "options",
            "choice requires at least 2 options",
        ),
        (
            "choice_9_options_refused",
            _base_choice_payload(options=nine_opts),
            False,
            "options",
            "choice allows at most 8 options",
        ),
        (
            "choice_option_missing_desc",
            _base_choice_payload(
                options=[
                    {"label": "A", "description": "Valid"},
                    {"label": "B", "description": "   "},
                ]
            ),
            False,
            "options[1].description",
            "each option requires non-empty description",
        ),
        (
            "choice_option_overlong_label",
            _base_choice_payload(
                options=[
                    {"label": "A" * 141, "description": "Valid"},
                    {"label": "B", "description": "Valid"},
                ]
            ),
            False,
            "options[0].label",
            "option label max length is 140",
        ),
        (
            "choice_option_overlong_desc",
            _base_choice_payload(
                options=[
                    {"label": "A", "description": "Valid"},
                    {"label": "B", "description": "D" * 801},
                ]
            ),
            False,
            "options[1].description",
            "option description max length is 800",
        ),
        (
            "free_text_with_options_refused",
            _base_free_text_payload(options=[{"label": "A", "description": "B"}]),
            False,
            "options",
            "free_text must have empty options []",
        ),
        (
            "free_text_with_object_rec_refused",
            _base_free_text_payload(
                recommendation={"option": 1, "reason": "x", "strength": "strong"},
                recommendation_strength="strong",
                recommendation_absence_reason=None,
            ),
            False,
            "recommendation",
            "free_text must have null recommendation",
        ),
        (
            "rec_bad_strength_none",
            _base_choice_payload(
                recommendation={"option": 1, "reason": "x", "strength": "none"},
                recommendation_strength="none",
            ),
            False,
            "recommendation.strength",
            "object recommendation cannot use strength 'none'",
        ),
        (
            "rec_bad_strength_unknown",
            _base_choice_payload(
                recommendation={"option": 1, "reason": "x", "strength": "extreme"},
                recommendation_strength="extreme",
            ),
            False,
            "recommendation.strength",
            "strength must be in closed 5-point enum",
        ),
        (
            "rec_top_strength_disagrees",
            _base_choice_payload(
                recommendation={"option": 1, "reason": "x", "strength": "strong"},
                recommendation_strength="weak",
            ),
            False,
            "recommendation_strength",
            "top-level recommendation_strength must not disagree with recommendation.strength",
        ),
        (
            "rec_object_with_absence_reason",
            _base_choice_payload(recommendation_absence_reason="Should not be present"),
            False,
            "recommendation_absence_reason",
            "object recommendation refuses non-null recommendation_absence_reason",
        ),
        (
            "rec_object_with_empty_absence_reason",
            _base_choice_payload(recommendation_absence_reason=""),
            False,
            "recommendation_absence_reason",
            "empty string is non-null and must be refused beside object recommendation",
        ),
        (
            "rec_option_int_zero",
            _base_choice_payload(
                recommendation={"option": 0, "reason": "x", "strength": "strong"}
            ),
            False,
            "recommendation.option",
            "1-based integer option rejects 0",
        ),
        (
            "rec_option_int_out_of_range",
            _base_choice_payload(
                recommendation={"option": 3, "reason": "x", "strength": "strong"}
            ),
            False,
            "recommendation.option",
            "1-based integer option rejects > len(options)",
        ),
        (
            "rec_option_unmatched_string",
            _base_choice_payload(
                recommendation={
                    "option": "No such option",
                    "reason": "x",
                    "strength": "strong",
                }
            ),
            False,
            "recommendation.option",
            "string option must match an options[].label exactly",
        ),
        (
            "rec_option_bool_true",
            _base_choice_payload(
                recommendation={"option": True, "reason": "x", "strength": "strong"}
            ),
            False,
            "recommendation.option",
            "bool True must be refused even though isinstance(True, int) is True",
        ),
        (
            "rec_option_bool_false",
            _base_choice_payload(
                recommendation={"option": False, "reason": "x", "strength": "strong"}
            ),
            False,
            "recommendation.option",
            "bool False must be refused",
        ),
        (
            "rec_null_wrong_strength",
            _base_choice_payload(
                recommendation=None,
                recommendation_strength="weak",
                recommendation_absence_reason="No evidence.",
            ),
            False,
            "recommendation_strength",
            "null recommendation requires recommendation_strength='none'",
        ),
        (
            "rec_null_missing_absence_reason",
            _base_choice_payload(
                recommendation=None,
                recommendation_strength="none",
            ),
            False,
            "recommendation_absence_reason",
            "null recommendation requires non-empty recommendation_absence_reason",
        ),
        (
            "evidence_bare_string",
            _base_choice_payload(evidence="single string"),
            False,
            "evidence",
            "evidence must be a list, not a bare string",
        ),
        (
            "evidence_over_12",
            _base_choice_payload(evidence=[f"fact {i}" for i in range(13)]),
            False,
            "evidence",
            "evidence caps at 12 items",
        ),
        (
            "evidence_non_string_item",
            _base_choice_payload(evidence=["valid", 99]),
            False,
            "evidence[1]",
            "each evidence entry must be a string",
        ),
        (
            "evidence_empty_item",
            _base_choice_payload(evidence=["   "]),
            False,
            "evidence[0]",
            "each evidence entry must be non-empty",
        ),
        (
            "evidence_item_over_400",
            _base_choice_payload(evidence=["e" * 401]),
            False,
            "evidence[0]",
            "each evidence entry max length is 400",
        ),
        (
            "evidence_empty_without_reason",
            _base_choice_payload(evidence=[]),
            False,
            "evidence_none_reason",
            "empty evidence requires evidence_none_reason",
        ),
        (
            "evidence_non_empty_with_none_reason",
            _base_choice_payload(
                evidence=["fact"], evidence_none_reason="should not exist"
            ),
            False,
            "evidence_none_reason",
            "non-empty evidence refuses non-null evidence_none_reason",
        ),
        (
            "uncertainty_over_600",
            _base_choice_payload(uncertainty="u" * 601),
            False,
            "uncertainty",
            "uncertainty max length is 600",
        ),
        (
            "uncertainty_non_string",
            _base_choice_payload(uncertainty=123),
            False,
            "uncertainty",
            "uncertainty must be string or null",
        ),
    ]
    failures: list[str] = []
    for case, payload, expected_ok, expected_field, why in rows:
        verdict = question_schema.validate_question_v2(payload, scope="artifact")
        if verdict.ok is not expected_ok:
            failures.append(
                f"[{case}] expected ok={expected_ok}, got ok={verdict.ok} "
                f"violations={verdict.violations!r}; this row exists because: {why}"
            )
        elif (
            not expected_ok
            and expected_field
            and not any(expected_field in v for v in verdict.violations)
        ):
            failures.append(
                f"[{case}] expected violation naming {expected_field!r}, got "
                f"{verdict.violations!r}; this row exists because: {why}"
            )
    _assert_table_empty(failures, len(rows), "cross-field validation rules")


def test_validate_question_v2_uncertainty_normalization() -> None:
    """Separate from tables because it checks exact clean['uncertainty'] normalization values."""
    for raw_val in (None, "", "   \n\t  ", "\033[33m   \033[0m"):
        verdict = question_schema.validate_question_v2(
            _base_choice_payload(uncertainty=raw_val), scope="artifact"
        )
        assert verdict.ok is True
        assert verdict.clean is not None
        assert verdict.clean["uncertainty"] is None

    omitted = _base_choice_payload()
    del omitted["uncertainty"]
    verdict_omitted = question_schema.validate_question_v2(omitted, scope="artifact")
    assert verdict_omitted.ok is True
    assert verdict_omitted.clean is not None
    assert verdict_omitted.clean["uncertainty"] is None


def test_validate_question_v2_governance_fields() -> None:
    rows: list[tuple[str, dict[str, Any], bool, str, str]] = [
        (
            "all_valid_governance",
            _base_choice_payload(
                owner="maintainer",
                finding_ids=["SR-001", "PR-003"],
                carrier=["26mew-ziv99", "abc123"],
                carrier_evidence=".aw/records/plans/pending/sample.ipd.md",
                carrier_declined="Out of scope per spec section 3.",
            ),
            True,
            "",
            "all optional governance fields accept valid typed values",
        ),
        (
            "all_none_governance",
            _base_choice_payload(
                owner=None,
                finding_ids=None,
                carrier=None,
                carrier_evidence=None,
                carrier_declined=None,
            ),
            True,
            "",
            "optional governance fields accept explicit None",
        ),
        (
            "empty_lists_governance",
            _base_choice_payload(finding_ids=[], carrier=[]),
            True,
            "",
            "finding_ids and carrier accept empty lists []",
        ),
        (
            "owner_empty",
            _base_choice_payload(owner="  "),
            False,
            "owner",
            "owner must be non-empty when present",
        ),
        (
            "owner_over_120",
            _base_choice_payload(owner="o" * 121),
            False,
            "owner",
            "owner max length is 120",
        ),
        (
            "owner_non_str",
            _base_choice_payload(owner=42),
            False,
            "owner",
            "owner must be a string",
        ),
        (
            "finding_ids_non_list",
            _base_choice_payload(finding_ids="SR-001"),
            False,
            "finding_ids",
            "finding_ids must be a list",
        ),
        (
            "finding_ids_empty_item",
            _base_choice_payload(finding_ids=["SR-001", ""]),
            False,
            "finding_ids[1]",
            "finding_ids items must be non-empty",
        ),
        (
            "carrier_non_list",
            _base_choice_payload(carrier="26mew-ziv99"),
            False,
            "carrier",
            "carrier must be a list",
        ),
        (
            "carrier_invalid_id",
            _base_choice_payload(carrier=["26mew-ziv99", "not-an-id"]),
            False,
            "carrier[1]",
            "carrier entries must be valid artifact IDs",
        ),
        (
            "carrier_evidence_empty",
            _base_choice_payload(carrier_evidence="  "),
            False,
            "carrier_evidence",
            "carrier_evidence must be non-empty",
        ),
        (
            "carrier_evidence_leading_slash",
            _base_choice_payload(carrier_evidence="/etc/passwd"),
            False,
            "carrier_evidence",
            "carrier_evidence rejects leading /",
        ),
        (
            "carrier_evidence_backslash",
            _base_choice_payload(carrier_evidence="a\\b.md"),
            False,
            "carrier_evidence",
            "carrier_evidence rejects backslash",
        ),
        (
            "carrier_evidence_windows_drive",
            _base_choice_payload(carrier_evidence="C:foo/bar.md"),
            False,
            "carrier_evidence",
            "carrier_evidence rejects Windows drive prefix",
        ),
        (
            "carrier_evidence_dotdot_prefix",
            _base_choice_payload(carrier_evidence="../secret.md"),
            False,
            "carrier_evidence",
            "carrier_evidence rejects leading .. segment",
        ),
        (
            "carrier_evidence_dotdot_middle",
            _base_choice_payload(carrier_evidence="a/../b.md"),
            False,
            "carrier_evidence",
            "carrier_evidence rejects interior .. segment",
        ),
        (
            "carrier_evidence_newline",
            _base_choice_payload(carrier_evidence="a/b.md\n"),
            False,
            "carrier_evidence",
            "carrier_evidence rejects newline control chars",
        ),
        (
            "carrier_evidence_tab",
            _base_choice_payload(carrier_evidence="a/\tb.md"),
            False,
            "carrier_evidence",
            "carrier_evidence rejects tab control chars",
        ),
        (
            "carrier_evidence_esc",
            _base_choice_payload(carrier_evidence="\033[31ma/b.md\033[0m"),
            False,
            "carrier_evidence",
            "carrier_evidence rejects escape control chars",
        ),
        (
            "carrier_declined_empty",
            _base_choice_payload(carrier_declined=" "),
            False,
            "carrier_declined",
            "carrier_declined must be non-empty",
        ),
        (
            "carrier_declined_over_400",
            _base_choice_payload(carrier_declined="d" * 401),
            False,
            "carrier_declined",
            "carrier_declined max length is 400",
        ),
    ]
    failures: list[str] = []
    for case, payload, expected_ok, expected_field, why in rows:
        verdict = question_schema.validate_question_v2(payload, scope="artifact")
        if verdict.ok is not expected_ok:
            failures.append(
                f"[{case}] expected ok={expected_ok}, got ok={verdict.ok} "
                f"violations={verdict.violations!r}; this row exists because: {why}"
            )
        elif not expected_ok and not any(
            expected_field in v for v in verdict.violations
        ):
            failures.append(
                f"[{case}] expected violation naming {expected_field!r}, got "
                f"{verdict.violations!r}; this row exists because: {why}"
            )
    _assert_table_empty(failures, len(rows), "optional governance field rules")


def test_validate_question_v2_ansi_stripping_and_control_char_rejection() -> None:
    def _with_field(field: str, value: str) -> dict[str, Any]:
        if field == "evidence_none_reason":
            return _base_choice_payload(evidence=[], evidence_none_reason=value)
        if field == "recommendation_absence_reason":
            return _base_free_text_payload(recommendation_absence_reason=value)
        if field == "evidence[0]":
            return _base_choice_payload(evidence=[value])
        if field == "options[0].label":
            opts = copy.deepcopy(_base_choice_payload()["options"])
            opts[0]["label"] = value
            return _base_choice_payload(options=opts)
        if field == "options[0].description":
            opts = copy.deepcopy(_base_choice_payload()["options"])
            opts[0]["description"] = value
            return _base_choice_payload(options=opts)
        if field == "recommendation.reason":
            rec = copy.deepcopy(_base_choice_payload()["recommendation"])
            rec["reason"] = value
            return _base_choice_payload(recommendation=rec)
        return _base_choice_payload(**{field: value})

    def _extract_clean(clean: dict[str, Any], field: str) -> str:
        if field == "evidence[0]":
            return clean["evidence"][0]
        if field == "options[0].label":
            return clean["options"][0]["label"]
        if field == "options[0].description":
            return clean["options"][0]["description"]
        if field == "recommendation.reason":
            return clean["recommendation"]["reason"]
        return clean[field]

    fields = [
        "set_id",
        "subject_and_purpose",
        "evidence[0]",
        "evidence_none_reason",
        "options[0].label",
        "options[0].description",
        "recommendation.reason",
        "recommendation_absence_reason",
        "uncertainty",
        "owner",
        "carrier_declined",
    ]

    failures: list[str] = []
    total = 0
    for field in fields:
        # 1. Valid ANSI SGR escapes are stripped cleanly and \n/\t survive
        total += 1
        sgr_val = "\033[1;32mclean\ttext\nline2\033[0m"
        verdict = question_schema.validate_question_v2(
            _with_field(field, sgr_val), scope="artifact"
        )
        if not verdict.ok or verdict.clean is None:
            failures.append(
                f"[{field}:sgr] expected ok=True after SGR strip, got {verdict.violations!r}; "
                "this row exists because: valid SGR ANSI sequences must be stripped before control checks"
            )
        else:
            got = _extract_clean(verdict.clean, field)
            if got != "clean\ttext\nline2":
                failures.append(
                    f"[{field}:sgr] expected stripped text 'clean\\ttext\\nline2', got {got!r}; "
                    "this row exists because: SGR ANSI must be stripped from clean output"
                )

        # 2. Non-SGR escape sequence and raw control chars are refused naming the field
        for bad_label, bad_val, why in (
            (
                "non_sgr_osc",
                "\033]0;hijack\007text",
                "non-SGR OSC escape must be refused",
            ),
            ("non_sgr_csi", "\033[2Jtext", "non-SGR CSI cursor escape must be refused"),
            ("raw_nul", "bad\x00text", "NUL byte must be refused"),
            ("trailing_cr", "badtext\r", "trailing CR must be refused before strip()"),
            ("c1_nel", "bad\x85text", "C1 Unicode Cc control char must be refused"),
        ):
            total += 1
            bad_verdict = question_schema.validate_question_v2(
                _with_field(field, bad_val), scope="artifact"
            )
            if bad_verdict.ok or not any(field in v for v in bad_verdict.violations):
                failures.append(
                    f"[{field}:{bad_label}] expected refusal naming {field!r}, got ok={bad_verdict.ok} "
                    f"violations={bad_verdict.violations!r}; this row exists because: {why}"
                )

    _assert_table_empty(
        failures,
        total,
        "ANSI SGR strip and control-character safety across R-02 fields",
    )


def test_control_character_helpers() -> None:
    rows: list[tuple[str, str, bool, str, str]] = [
        (
            "plain_text",
            "hello world",
            False,
            "hello world",
            "plain ASCII has no disallowed control chars",
        ),
        (
            "newline_and_tab",
            "line1\n\tline2",
            False,
            "line1\n\tline2",
            "newline and tab are explicitly allowed",
        ),
        (
            "bell_and_nul",
            "a\x00b\x07c",
            True,
            "abc",
            "C0 controls other than \\n/\\t are stripped",
        ),
        (
            "del_and_cr",
            "a\rb\x7fc",
            True,
            "abc",
            "CR and DEL are disallowed and stripped",
        ),
        (
            "c1_control",
            "a\x9bc\x85d",
            True,
            "acd",
            "Unicode Cc C1 controls are disallowed and stripped",
        ),
        (
            "mixed_preserve_nl_tab",
            "x\x01\n\ty\x1bz",
            True,
            "x\n\tyz",
            "strip preserves \\n and \\t while dropping disallowed controls",
        ),
    ]
    failures: list[str] = []
    for case, text, expected_has, expected_stripped, why in rows:
        has_bad = question_schema.has_disallowed_control_chars(text)
        inbox_has_bad = question_inbox._has_disallowed_control_chars(text)
        stripped = question_schema.strip_disallowed_control_chars(text)
        if (
            has_bad is not expected_has
            or inbox_has_bad is not expected_has
            or stripped != expected_stripped
        ):
            failures.append(
                f"[{case}] expected has={expected_has} stripped={expected_stripped!r}, "
                f"got has={has_bad} inbox={inbox_has_bad} stripped={stripped!r}; "
                f"this row exists because: {why}"
            )
    _assert_table_empty(failures, len(rows), "control-character helpers")


# --------------------------------------------------------------------------------------
# E-03 / V-03: Resolution validator
# --------------------------------------------------------------------------------------


def test_validate_resolution_v2_rules() -> None:
    rows: list[tuple[str, Any, bool, str, dict[str, Any] | None, str]] = [
        (
            "non_mapping",
            ["resolved"],
            False,
            "payload",
            None,
            "non-mapping fails closed without raising",
        ),
        ("missing_status", {}, False, "status", None, "status is required"),
        (
            "bad_status",
            {"status": "closed"},
            False,
            "status",
            None,
            "status must be in QUESTION_STATUSES",
        ),
        (
            "resolved_z_utc",
            _base_resolved_payload(resolved_at="2026-12-06T19:00:00Z"),
            True,
            "",
            {"status": "resolved", "resolved_at": "2026-12-06T19:00:00Z"},
            "UTC timestamp with trailing Z is accepted (Python 3.9+ safe)",
        ),
        (
            "resolved_lowercase_z_utc",
            _base_resolved_payload(resolved_at="2026-12-06T19:00:00z"),
            True,
            "",
            {"status": "resolved", "resolved_at": "2026-12-06T19:00:00z"},
            "UTC timestamp with lowercase trailing z is accepted",
        ),
        (
            "resolved_plus_00_utc",
            _base_resolved_payload(resolved_at="2026-12-06T19:00:00+00:00"),
            True,
            "",
            {"status": "resolved", "resolved_at": "2026-12-06T19:00:00+00:00"},
            "UTC timestamp with +00:00 offset is accepted",
        ),
        (
            "resolved_naive_timestamp_refused",
            _base_resolved_payload(resolved_at="2026-12-06T19:00:00"),
            False,
            "resolved_at",
            None,
            "naive timestamp without timezone must be refused",
        ),
        (
            "resolved_non_utc_offset_refused",
            _base_resolved_payload(resolved_at="2026-12-06T19:00:00+05:00"),
            False,
            "resolved_at",
            None,
            "non-UTC offset (+05:00) must be refused",
        ),
        (
            "resolved_non_iso_refused",
            _base_resolved_payload(resolved_at="not-a-date"),
            False,
            "resolved_at",
            None,
            "non-ISO timestamp string must be refused",
        ),
        (
            "user_missing_reason_defaults",
            {k: v for k, v in _base_resolved_payload().items() if k != "reason"},
            True,
            "",
            {"reason": "No reason was given."},
            "user resolution with omitted reason defaults to 'No reason was given.'",
        ),
        (
            "user_none_reason_defaults",
            _base_resolved_payload(reason=None),
            True,
            "",
            {"reason": "No reason was given."},
            "user resolution with None reason defaults to 'No reason was given.'",
        ),
        (
            "user_blank_ansi_reason_defaults",
            _base_resolved_payload(reason="\033[33m   \t\n  \033[0m"),
            True,
            "",
            {"reason": "No reason was given."},
            "user resolution with blank/ANSI-only reason defaults to 'No reason was given.'",
        ),
        (
            "evidence_valid_citation",
            _base_resolved_payload(
                resolved_by="evidence",
                reason="\033[1mDECISIONS.md D12\033[0m",
            ),
            True,
            "",
            {"resolved_by": "evidence", "reason": "DECISIONS.md D12"},
            "evidence resolution with cited rule passes and strips ANSI",
        ),
        (
            "evidence_missing_reason_refused",
            {
                k: v
                for k, v in _base_resolved_payload(resolved_by="evidence").items()
                if k != "reason"
            },
            False,
            "reason",
            None,
            "evidence resolution requires a rule citation",
        ),
        (
            "evidence_blank_reason_refused",
            _base_resolved_payload(resolved_by="evidence", reason="   "),
            False,
            "reason",
            None,
            "evidence resolution refuses blank reason",
        ),
        (
            "evidence_default_reason_literal_refused",
            _base_resolved_payload(
                resolved_by="evidence", reason="No reason was given."
            ),
            False,
            "reason",
            None,
            "evidence resolution refuses literal 'No reason was given.'",
        ),
        (
            "evidence_ansi_default_reason_refused",
            _base_resolved_payload(
                resolved_by="evidence", reason="\033[31mNo reason was given.\033[0m"
            ),
            False,
            "reason",
            None,
            "evidence resolution refuses ANSI-wrapped 'No reason was given.'",
        ),
        (
            "deferred_without_answer_or_resolved_by",
            {
                "status": "deferred",
                "defer_trigger": "Revisit when kiro runner lands.",
                "resolution_source": "migration",
            },
            True,
            "",
            {
                "status": "deferred",
                "defer_trigger": "Revisit when kiro runner lands.",
                "resolution_source": "migration",
            },
            "deferred status accepts defer_trigger without answer or resolved_by",
        ),
        (
            "deferred_missing_trigger_refused",
            {"status": "deferred"},
            False,
            "defer_trigger",
            None,
            "deferred status requires non-empty defer_trigger",
        ),
        (
            "deferred_overlong_trigger_refused",
            {"status": "deferred", "defer_trigger": "t" * 401},
            False,
            "defer_trigger",
            None,
            "defer_trigger max length is 400",
        ),
        (
            "open_without_resolution_fields",
            {"status": "open"},
            True,
            "",
            {"status": "open"},
            "open status requires no resolution fields",
        ),
        (
            "stale_without_resolution_fields",
            {"status": "stale"},
            True,
            "",
            {"status": "stale"},
            "stale status requires no resolution fields",
        ),
        (
            "answer_over_4000_refused",
            _base_resolved_payload(answer="a" * 4001),
            False,
            "answer",
            None,
            "answer max length is 4000",
        ),
        (
            "unknown_resolution_source_refused",
            _base_resolved_payload(resolution_source="email"),
            False,
            "resolution_source",
            None,
            "resolution_source must be in closed enum",
        ),
        (
            "unknown_resolved_by_refused",
            _base_resolved_payload(resolved_by="agent"),
            False,
            "resolved_by",
            None,
            "resolved_by must be 'user' or 'evidence'",
        ),
        (
            "ansi_stripped_on_answer_reason_defer",
            {
                "status": "resolved",
                "answer": "\033[32mOption 1\033[0m",
                "reason": "\033[34mApproved by maintainer\033[0m",
                "defer_trigger": "\033[35mAfter v2\033[0m",
                "resolved_by": "user",
                "resolution_source": "runner",
                "resolved_at": "2026-12-06T19:00:00Z",
            },
            True,
            "",
            {
                "answer": "Option 1",
                "reason": "Approved by maintainer",
                "defer_trigger": "After v2",
            },
            "valid ANSI SGR escapes are stripped from answer, reason, and defer_trigger",
        ),
        (
            "control_char_in_answer_refused",
            _base_resolved_payload(answer="Option\x071"),
            False,
            "answer",
            None,
            "disallowed control char in answer must be refused",
        ),
        (
            "control_char_in_reason_refused",
            _base_resolved_payload(reason="ok\x1b[2Jbad"),
            False,
            "reason",
            None,
            "non-SGR escape in reason must be refused",
        ),
        (
            "control_char_in_defer_trigger_refused",
            {"status": "deferred", "defer_trigger": "wait\runtil next release"},
            False,
            "defer_trigger",
            None,
            "disallowed control char in defer_trigger must be refused",
        ),
    ]
    failures: list[str] = []
    for case, payload, expected_ok, expected_field, expected_subset, why in rows:
        verdict = question_schema.validate_resolution_v2(payload)
        if verdict.ok is not expected_ok:
            failures.append(
                f"[{case}] expected ok={expected_ok}, got ok={verdict.ok} "
                f"violations={verdict.violations!r}; this row exists because: {why}"
            )
        elif not expected_ok and not any(
            expected_field in v for v in verdict.violations
        ):
            failures.append(
                f"[{case}] expected violation naming {expected_field!r}, got "
                f"{verdict.violations!r}; this row exists because: {why}"
            )
        elif expected_ok and expected_subset is not None:
            assert verdict.clean is not None
            for k, v in expected_subset.items():
                if verdict.clean.get(k) != v:
                    failures.append(
                        f"[{case}] clean[{k!r}] expected {v!r}, got {verdict.clean.get(k)!r}; "
                        f"this row exists because: {why}"
                    )
    _assert_table_empty(failures, len(rows), "resolution validation rules")


# --------------------------------------------------------------------------------------
# E-04 / V-04: v1 normalization and fingerprint parity
# --------------------------------------------------------------------------------------


def _sample_v1_record(**overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "schema": "aw.question/v1",
        "question_id": "01-26mew-ziv99-a1-q1",
        "run_id": "run-20261206T192153Z-1",
        "artifact_id6": "26mew-ziv99",
        "artifact_path": ".aw/records/plans/pending/sample.ipd.md",
        "artifact_hash": "0" * 64,
        "gates_verdict": True,
        "text": "Should we keep strict validation?",
        "options": ["Yes, keep strict", "No, allow partial"],
        "option_details": ["Refuse missing keys.", ""],
        "allow_free_text": True,
        "evidence": ["Spec 95cah-bic45 R-02."],
        "action": "execute",
        "created_at": "2026-12-06T19:00:00+00:00",
        "status": "open",
    }
    record.update(overrides)
    return record


def test_normalize_v1_question_cases_validate_as_v2() -> None:
    rows: list[tuple[str, dict[str, Any], dict[str, Any], str]] = [
        (
            "choice_with_blank_detail_and_no_rec",
            _sample_v1_record(),
            {
                "question_kind": "choice",
                "options": [
                    {
                        "label": "Yes, keep strict",
                        "description": "Refuse missing keys.",
                    },
                    {"label": "No, allow partial", "description": "No, allow partial"},
                ],
                "recommendation": None,
                "recommendation_strength": "none",
                "recommendation_absence_reason": "Recorded under aw.question/v1; no recommendation was recorded.",
            },
            "parallel option_details fall back to label when blank; missing rec normalizes cleanly",
        ),
        (
            "choice_without_option_details",
            {k: v for k, v in _sample_v1_record().items() if k != "option_details"},
            {
                "question_kind": "choice",
                "options": [
                    {"label": "Yes, keep strict", "description": "Yes, keep strict"},
                    {"label": "No, allow partial", "description": "No, allow partial"},
                ],
            },
            "missing option_details uses each option label as its description",
        ),
        (
            "options_none_becomes_free_text",
            _sample_v1_record(options=None, option_details=None),
            {
                "question_kind": "free_text",
                "options": [],
                "recommendation": None,
                "recommendation_strength": "none",
            },
            "v1 options=None normalizes to free_text",
        ),
        (
            "options_empty_becomes_free_text",
            _sample_v1_record(options=[], option_details=[]),
            {
                "question_kind": "free_text",
                "options": [],
                "recommendation": None,
                "recommendation_strength": "none",
            },
            "v1 options=[] normalizes to free_text",
        ),
        (
            "matched_rec_with_valid_strength",
            _sample_v1_record(
                recommendation="Yes, keep strict",
                recommendation_strength="STRONG",
            ),
            {
                "recommendation": {
                    "option": "Yes, keep strict",
                    "reason": "Yes, keep strict",
                    "strength": "strong",
                },
                "recommendation_strength": "strong",
            },
            "matched option label + valid strength produces object recommendation",
        ),
        (
            "matched_rec_without_strength_falls_back_to_none",
            _sample_v1_record(
                recommendation="Yes, keep strict",
                recommendation_strength=None,
            ),
            {
                "recommendation": None,
                "recommendation_strength": "none",
                "recommendation_absence_reason": "Yes, keep strict",
            },
            "matched option label without valid 5-point strength falls back to null rec with original text",
        ),
        (
            "unmatched_rec_with_strong_strength_resets_to_none",
            _sample_v1_record(
                recommendation="Pick option one for lower risk.",
                recommendation_strength="strong",
            ),
            {
                "recommendation": None,
                "recommendation_strength": "none",
                "recommendation_absence_reason": "Pick option one for lower risk.",
            },
            "unmatched v1 recommendation resets strength to 'none' and preserves text in absence reason",
        ),
        (
            "empty_evidence_sets_none_reason",
            _sample_v1_record(evidence=[], uncertainty="   "),
            {
                "evidence": [],
                "evidence_none_reason": "Recorded under aw.question/v1; no evidence list was recorded.",
                "uncertainty": None,
            },
            "empty v1 evidence populates evidence_none_reason and blank uncertainty becomes None",
        ),
    ]
    failures: list[str] = []
    for case, v1_rec, expected_subset, why in rows:
        norm = question_schema.normalize_v1_question(v1_rec)
        verdict = question_schema.validate_question_v2(norm, scope="run")
        if not verdict.ok:
            failures.append(
                f"[{case}] normalized record failed validate_question_v2: {verdict.violations!r}; "
                f"this row exists because: {why}"
            )
            continue
        for k, v in expected_subset.items():
            if norm.get(k) != v:
                failures.append(
                    f"[{case}] norm[{k!r}] expected {v!r}, got {norm.get(k)!r}; "
                    f"this row exists because: {why}"
                )
        if norm.get("evidence") and "evidence_none_reason" in norm:
            failures.append(
                f"[{case}] non-empty evidence must omit evidence_none_reason; this row exists because: {why}"
            )
        if (
            isinstance(norm.get("recommendation"), dict)
            and "recommendation_absence_reason" in norm
        ):
            failures.append(
                f"[{case}] object recommendation must omit recommendation_absence_reason; this row exists because: {why}"
            )
    _assert_table_empty(failures, len(rows), "v1 normalization rules")


def test_normalize_v1_question_v2_idempotence() -> None:
    """Separate from tables because it tests an idempotence and shallow-copy pair."""
    v2 = _base_choice_payload()
    copied = question_schema.normalize_v1_question(v2)
    assert copied == v2
    assert copied is not v2


def test_normalize_v1_oversized_lossless_and_fingerprint_parity() -> None:
    """Separate from tables because it compares dynamic fingerprints across v1, normalized v2, and inbox."""
    long_text = "Context: " + ("word " * 500) + "Choose?"
    assert len(long_text) > question_schema.MAX_SUBJECT_AND_PURPOSE_LENGTH
    v1 = _sample_v1_record(text=long_text, options=["Beta!", "Alpha?"])
    norm = question_schema.normalize_v1_question(v1)
    assert norm["subject_and_purpose"] == long_text

    fp_schema_v2 = question_schema.question_fingerprint_v2(norm)
    fp_inbox_v2 = question_inbox.question_fingerprint_v2(norm)
    fp_inbox_v1 = question_inbox.question_fingerprint(v1["text"], v1["options"])
    fp_inbox_v2_opts = question_inbox.question_fingerprint(
        norm["subject_and_purpose"], norm["options"]
    )

    assert len(fp_schema_v2) == 16
    assert fp_schema_v2 == fp_inbox_v2 == fp_inbox_v1 == fp_inbox_v2_opts

    # Reordered options, mixed case, extra whitespace, and trailing punctuation produce same fingerprint
    v2_variant = _base_choice_payload(
        subject_and_purpose="  " + long_text.upper() + "... ",
        options=[
            {
                "label": "ALPHA",
                "description": "Different description does not alter fingerprint",
            },
            {"label": "  beta  ", "description": "Another description"},
        ],
    )
    assert question_schema.question_fingerprint_v2(v2_variant) == fp_schema_v2
    assert (
        question_inbox.question_fingerprint(
            v2_variant["subject_and_purpose"], v2_variant["options"]
        )
        == fp_schema_v2
    )


def test_clarifies_question_id_validation_and_preservation_matrix() -> None:
    """80zoc-hij59 E-01 / V-01: validates optional clarifies_question_id across worker and run scopes."""
    rows: list[tuple[str, str, Any, bool, Any, str, str]] = [
        (
            "worker_valid_run_qid",
            "worker",
            "01-80zoc-hij59-a1-q1",
            True,
            "01-80zoc-hij59-a1-q1",
            "",
            "worker rewrite citing canonical run-scoped parent QID must be accepted and preserved",
        ),
        (
            "worker_valid_local_qid",
            "worker",
            "q-cache-mode",
            True,
            "q-cache-mode",
            "",
            "worker rewrite citing worker-local parent QID must be accepted and preserved",
        ),
        (
            "run_valid_run_qid",
            "run",
            "01-80zoc-hij59-a1-q1",
            True,
            "01-80zoc-hij59-a1-q1",
            "",
            "run-scope record preserves validated clarifies_question_id",
        ),
        (
            "worker_none_omitted",
            "worker",
            None,
            True,
            None,
            "",
            "explicit null clarifies_question_id is valid and stays absent from clean output",
        ),
        (
            "run_none_omitted",
            "run",
            None,
            True,
            None,
            "",
            "explicit null clarifies_question_id stays absent in run scope too",
        ),
        (
            "worker_empty_rejected",
            "worker",
            "",
            False,
            None,
            "clarifies_question_id must be non-empty",
            "empty string clarifies_question_id must be refused",
        ),
        (
            "worker_control_char_rejected",
            "worker",
            "q1\n",
            False,
            None,
            "control characters",
            "control characters in clarifies_question_id must be refused",
        ),
        (
            "run_control_char_null_rejected",
            "run",
            "01-80zoc-hij59-a1-q1\x00",
            False,
            None,
            "control characters",
            "NUL control character in clarifies_question_id must be refused in run scope",
        ),
        (
            "worker_overlength_rejected",
            "worker",
            "a" * 121,
            False,
            None,
            "exceeds 120 characters",
            "clarifies_question_id over 120 chars must be refused",
        ),
        (
            "run_traversal_rejected",
            "run",
            "../secrets",
            False,
            None,
            "does not match run or worker QID pattern",
            "path-traversal string must be rejected by QID grammar",
        ),
        (
            "worker_non_string_rejected",
            "worker",
            123,
            False,
            None,
            "must be a string or null",
            "non-string clarifies_question_id must be refused",
        ),
    ]
    failures: list[str] = []
    for case, scope, raw_cid, expect_ok, expect_val, expect_substr, why in rows:
        qid = "01-26mew-ziv99-a2-q1" if scope == "run" else "q1"
        payload = _base_choice_payload(qid=qid, clarifies_question_id=raw_cid)
        verdict = question_schema.validate_question_v2(payload, scope=scope)
        if verdict.ok != expect_ok:
            failures.append(
                f"[{case}] ok={verdict.ok} != {expect_ok} (violations={verdict.violations!r}); "
                f"this row exists because: {why}"
            )
            continue
        if expect_ok:
            assert verdict.clean is not None
            if expect_val is None:
                if "clarifies_question_id" in verdict.clean:
                    failures.append(
                        f"[{case}] expected clarifies_question_id absent, got {verdict.clean['clarifies_question_id']!r}; "
                        f"this row exists because: {why}"
                    )
            elif verdict.clean.get("clarifies_question_id") != expect_val:
                failures.append(
                    f"[{case}] clean clarifies_question_id={verdict.clean.get('clarifies_question_id')!r} != {expect_val!r}; "
                    f"this row exists because: {why}"
                )
        else:
            joined = " ; ".join(verdict.violations)
            if expect_substr not in joined:
                failures.append(
                    f"[{case}] expected {expect_substr!r} in violations {verdict.violations!r}; "
                    f"this row exists because: {why}"
                )
    _assert_table_empty(failures, len(rows), "clarifies_question_id validation")

    # Verify v1 normalization and inbox read_question_v2 preserve non-None and omit None
    v1_linked = _sample_v1_record(clarifies_question_id="01-19niq-dom55-a1-q1")
    norm_linked = question_schema.normalize_v1_question(v1_linked)
    assert norm_linked.get("clarifies_question_id") == "01-19niq-dom55-a1-q1"
    read_linked = question_inbox.read_question_v2(v1_linked)
    assert read_linked.get("clarifies_question_id") == "01-19niq-dom55-a1-q1"

    v1_null = _sample_v1_record(clarifies_question_id=None)
    assert "clarifies_question_id" not in question_schema.normalize_v1_question(v1_null)
    assert "clarifies_question_id" not in question_inbox.read_question_v2(v1_null)

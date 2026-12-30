#!/usr/bin/env python3
"""Behavioral tests for agent_workflows.turn_telemetry (spec 11dih-koc76 R-01, R-03, R-04)."""

from __future__ import annotations

from decimal import Decimal
import json
from pathlib import Path
import socket
from typing import Any
import urllib.request

import pytest

from agent_workflows import project_schema, run_analytics_pricing, turn_telemetry


# --- E-01 / AC-01: TURN_ROLES, log_suffix mapping, retry precedence, dispatch turn_index ---------


@pytest.mark.core
def test_turn_roles_closed_16_member_registry() -> None:
    expected = (
        "execute",
        "verify",
        "correction",
        "carrier-verification",
        "gate-answer",
        "merge-conflict",
        "defect-reask",
        "questions-reask",
        "nogo-answer-reask",
        "combined-red",
        "spec-anchor",
        "hook-refusal",
        "audit",
        "review",
        "review-step",
        "produce",
    )
    assert turn_telemetry.TURN_ROLES == expected
    assert len(turn_telemetry.TURN_ROLES) == 16
    assert "nogo-answer-reask" in turn_telemetry.TURN_ROLES


@pytest.mark.parametrize(
    ("vpre", "suffix", "action", "expected"),
    [
        (None, None, "execute", "execute"),
        (None, "", "execute", "execute"),
        (None, "", "review", "review"),
        (None, "", "produce", "produce"),
        (None, "", "plan", "produce"),
        (None, "", "graduate", "produce"),
        (None, "", "validate", "audit"),
        (None, "", "audit", "audit"),
        (None, "", None, "execute"),
        (None, "fresh-session", "execute", "execute"),
        (None, "fresh-session", "review", "review"),
        (None, "fresh-session", "validate", "audit"),
        (None, "inject-1", "execute", "execute"),
        (None, "inject-12", "plan", "produce"),
        (None, "inject-2", "validate", "audit"),
        ("verify", None, "execute", "verify"),
        ("verify", "", "execute", "verify"),
        (None, "verify", "execute", "verify"),
        (None, "audit", "execute", "audit"),
        (None, "conformance-correction-1", "execute", "correction"),
        (None, "conformance-correction-14", "plan", "correction"),
        (None, "set-correction-1", "graduate", "correction"),
        (None, "review-orchestrator-correction-2", "review", "correction"),
        (None, "review-step-01-plan", "review", "review-step"),
        (None, "review-step-01-plan-reask", "review", "review-step"),
        (None, "review-step-02-split", "review", "review-step"),
        (None, "review-step-06-s6-p02", "review", "review-step"),
        (None, "review-step-11-r1-p03", "review", "review-step"),
        (None, "questions-reask", "execute", "questions-reask"),
        (None, "nogo-answer-reask", "review", "nogo-answer-reask"),
        (None, "defect-reask", "execute", "defect-reask"),
        (None, "gate-answer", "execute", "gate-answer"),
        (None, "merge-conflict", "execute", "merge-conflict"),
        (None, "combined-red", "execute", "combined-red"),
        (None, "carrier-verification", "execute", "carrier-verification"),
        (None, "spec-anchor", "execute", "spec-anchor"),
        (None, "hook-refusal", "execute", "hook-refusal"),
    ],
)
def test_map_turn_role_registered_suffixes_and_actions(
    vpre: str | None, suffix: str | None, action: str | None, expected: str
) -> None:
    assert turn_telemetry.is_registered_log_suffix(suffix) is True
    role = turn_telemetry.map_turn_role(vpre, suffix, action, strict_suffix=True)
    assert role == expected
    assert role in turn_telemetry.TURN_ROLES


def test_map_turn_role_correction_retry_precedence() -> None:
    # Primary turns map to "correction" on an unsuffixed turn_correction_packet retry.
    for suffix in (None, "", "fresh-session", "inject-1", "inject-3"):
        for action in ("execute", "review", "plan", "graduate", "validate"):
            assert (
                turn_telemetry.map_turn_role(
                    None,
                    suffix,
                    action,
                    is_turn_correction_retry=True,
                    strict_suffix=True,
                )
                == "correction"
            )

    # Explicit non-primary prefixes/suffixes keep their own role even on retry attempts.
    assert (
        turn_telemetry.map_turn_role(
            "verify",
            None,
            "execute",
            is_turn_correction_retry=True,
            strict_suffix=True,
        )
        == "verify"
    )
    for suffix, expected in (
        ("verify", "verify"),
        ("questions-reask", "questions-reask"),
        ("nogo-answer-reask", "nogo-answer-reask"),
        ("defect-reask", "defect-reask"),
        ("gate-answer", "gate-answer"),
        ("merge-conflict", "merge-conflict"),
        ("combined-red", "combined-red"),
        ("carrier-verification", "carrier-verification"),
        ("spec-anchor", "spec-anchor"),
        ("hook-refusal", "hook-refusal"),
        ("audit", "audit"),
        ("review-step-01-plan", "review-step"),
        ("review-step-02-r1-reask", "review-step"),
        ("conformance-correction-1", "correction"),
        ("set-correction-2", "correction"),
        ("review-orchestrator-correction-1", "correction"),
    ):
        assert (
            turn_telemetry.map_turn_role(
                None,
                suffix,
                "execute",
                is_turn_correction_retry=True,
                strict_suffix=True,
            )
            == expected
        )


@pytest.mark.parametrize(
    "bad_suffix",
    [
        "unregistered-suffix",
        "inject-0",
        "inject-abc",
        "set-correction-0",
        "conformance-correction-",
        "review-step-",
        "review-step-01-",
        "VERIFY",
        "questions-reask-extra",
    ],
)
def test_unregistered_log_suffix_refused_in_strict_mode(bad_suffix: str) -> None:
    assert turn_telemetry.is_registered_log_suffix(bad_suffix) is False
    with pytest.raises(ValueError, match="unregistered turn log_suffix"):
        turn_telemetry.map_turn_role(None, bad_suffix, "execute", strict_suffix=True)


def test_attempt_is_turn_correction_retry_reads_prior_attempt() -> None:
    state = {
        "queue": [
            {
                "position": 1,
                "id6": "34mub-ses61",
                "action": "execute",
                "attempts": [
                    {
                        "number": 1,
                        "disposition": "failed-safely",
                        "turn_correction": {"attempt": 1, "of": 2},
                    },
                    {"number": 2, "disposition": "interrupted"},
                    {"number": 3, "disposition": "executed"},
                ],
            },
            {
                "position": 2,
                "id6": "57faf-dun31",
                "action": "review",
                "attempts": [
                    {"number": 1, "disposition": "interrupted"},
                    {"number": 2, "disposition": "reviewed"},
                ],
            },
        ]
    }
    assert turn_telemetry.attempt_is_turn_correction_retry(state, 1, 1) is False
    assert turn_telemetry.attempt_is_turn_correction_retry(state, 1, 2) is True
    assert turn_telemetry.attempt_is_turn_correction_retry(state, 1, 3) is False
    assert turn_telemetry.attempt_is_turn_correction_retry(state, 2, 2) is False
    assert turn_telemetry.attempt_is_turn_correction_retry(state, 99, 2) is False
    assert turn_telemetry.attempt_is_turn_correction_retry(None, 1, 2) is False


def test_resolve_dispatch_turn_indices_state_events_and_legacy_0step() -> None:
    # 1. Durable state.json turn_dispatches wins even when filenames/timestamps differ
    #    and preserves ordinal slots for 0-step turns (and missing-file dispatches).
    state = {
        "queue": [
            {
                "position": 1,
                "id6": "34mub-ses61",
                "attempts": [
                    {
                        "number": 1,
                        "turn_dispatches": [
                            {
                                "dispatch_ordinal": 1,
                                "log_suffix": "",
                                "turn_role": "execute",
                                "turn_index": 1,
                                "log_path": "sessions/01-34mub-ses61-attempt-1.jsonl",
                                "started_at": "2026-12-29T10:00:00Z",
                            },
                            {
                                "dispatch_ordinal": 2,
                                "log_suffix": "inject-1",
                                "turn_role": "execute",
                                "turn_index": 2,
                                "log_path": "sessions/01-34mub-ses61-attempt-1-inject-1.jsonl",
                                "started_at": "2026-12-29T10:01:00Z",
                            },
                            {
                                "dispatch_ordinal": 3,
                                "log_suffix": "inject-2",
                                "turn_role": "execute",
                                "turn_index": 3,
                                "log_path": "sessions/01-34mub-ses61-attempt-1-inject-2.jsonl",
                                "started_at": "2026-12-29T10:02:00Z",
                            },
                        ],
                    }
                ],
            }
        ]
    }
    # Pass entries out of order and omit dispatch 1 (simulating a crashed 0-file turn):
    # dispatch 3 must still get 3 and dispatch 2 must still get 2.
    entries_missing_first = [
        {
            "item_position": 1,
            "attempt": 1,
            "turn_role": "execute",
            "log_suffix": "inject-2",
            "log_path": "01-34mub-ses61-attempt-1-inject-2.jsonl",
            "first_epoch": 100.0,
        },
        {
            "item_position": 1,
            "attempt": 1,
            "turn_role": "execute",
            "log_suffix": "inject-1",
            "log_path": "01-34mub-ses61-attempt-1-inject-1.jsonl",
            "first_epoch": 200.0,
        },
    ]
    assert turn_telemetry.resolve_dispatch_turn_indices(
        entries_missing_first, state=state
    ) == [3, 2]

    # 2. Fallback to events.jsonl turn-dispatched when state has no turn_dispatches.
    events = [
        {
            "event": "turn-dispatched",
            "item_position": 2,
            "attempt": 1,
            "turn_role": "review-step",
            "dispatch_ordinal": 1,
            "log_suffix": "review-step-01-plan",
            "log_path": "sessions/02-57faf-dun31-attempt-1-review-step-01-plan.jsonl",
            "started_at": "2026-12-29T10:10:00Z",
        },
        {
            "event": "turn-dispatched",
            "item_position": 2,
            "attempt": 1,
            "turn_role": "review-step",
            "dispatch_ordinal": 2,
            "log_suffix": "review-step-02-r1",
            "log_path": "sessions/02-57faf-dun31-attempt-1-review-step-02-r1.jsonl",
            "started_at": "2026-12-29T10:11:00Z",
        },
    ]
    event_entries = [
        {
            "item_position": 2,
            "attempt": 1,
            "turn_role": "review-step",
            "log_suffix": "review-step-02-r1",
            "log_path": "02-57faf-dun31-attempt-1-review-step-02-r1.jsonl",
            "first_epoch": 1700000010.0,
        },
        {
            "item_position": 2,
            "attempt": 1,
            "turn_role": "review-step",
            "log_suffix": "review-step-01-plan",
            "log_path": "02-57faf-dun31-attempt-1-review-step-01-plan.jsonl",
            "first_epoch": None,  # 0-step empty turn
        },
    ]
    assert turn_telemetry.resolve_dispatch_turn_indices(
        event_entries, state={"queue": []}, events=events
    ) == [2, 1]

    # 3. Legacy fallback with no state/events preserves 0-step empty turn before later turn.
    legacy_entries = [
        {
            "item_position": 3,
            "attempt": 1,
            "turn_role": "review-step",
            "log_suffix": "review-step-02-r1",
            "filename": "03-79yus-tak74-attempt-1-review-step-02-r1.jsonl",
            "first_epoch": 1700000020.0,
        },
        {
            "item_position": 3,
            "attempt": 1,
            "turn_role": "review-step",
            "log_suffix": "review-step-01-plan",
            "filename": "03-79yus-tak74-attempt-1-review-step-01-plan.jsonl",
            "first_epoch": None,
        },
    ]
    assert turn_telemetry.resolve_dispatch_turn_indices(legacy_entries) == [2, 1]


# --- E-02 / AC-04: AwItemTracker and build_turn_items_split --------------------------------------


def test_aw_item_tracker_fences_markers_and_attribution_errors() -> None:
    tracker = turn_telemetry.AwItemTracker(known_item_ids={"E-01", "E-02", "V-01a"})
    assert tracker.active_item_id == "unattributed"
    assert tracker.attribution_errors == 0

    # Fenced backtick and tilde blocks must not switch items or increment errors.
    tracker.feed_text(
        "Intro before marker\n"
        "```markdown\n"
        "AW-ITEM: E-01\n"
        "AW-ITEM: E-99\n"
        "```\n"
        "~~~\n"
        "AW-ITEM: BOGUS\n"
        "~~~\n"
    )
    assert tracker.active_item_id == "unattributed"
    assert tracker.attribution_errors == 0

    # Valid known marker activates item; AW-REVIEW and AW-TIER never collide.
    tracker.feed_text("AW-ITEM: E-01\nDoing work.\nAW-TIER: T2\nAW-REVIEW: DONE\n")
    assert tracker.active_item_id == "E-01"
    assert tracker.attribution_errors == 0

    # Unknown checklist ID routes to unattributed and increments attribution_errors once.
    tracker.feed_text("AW-ITEM: E-99\nMore work on unknown item.\n")
    assert tracker.active_item_id == "unattributed"
    assert tracker.attribution_errors == 1

    # Syntactically invalid marker routes to unattributed and increments attribution_errors once.
    tracker.feed_text("AW-ITEM: NOT-AN-ID\n")
    assert tracker.active_item_id == "unattributed"
    assert tracker.attribution_errors == 2

    # Blank AW-ITEM line also counts as syntactically invalid.
    tracker.feed_text("AW-ITEM:   \n")
    assert tracker.active_item_id == "unattributed"
    assert tracker.attribution_errors == 3

    # Subsequent valid marker recovers cleanly.
    tracker.feed_text("  AW-ITEM: V-01a  \nAW-REVIEW: AGAIN\n")
    assert tracker.active_item_id == "V-01a"
    assert tracker.attribution_errors == 3


def test_aw_item_tracker_without_known_item_ids_accepts_valid_syntax() -> None:
    tracker = turn_telemetry.AwItemTracker()
    tracker.feed_text("AW-ITEM: E-05\n")
    assert tracker.active_item_id == "E-05"
    assert tracker.attribution_errors == 0
    tracker.feed_text("AW-ITEM: BAD\n")
    assert tracker.active_item_id == "unattributed"
    assert tracker.attribution_errors == 0


def test_build_turn_items_split_zero_step_and_omitted_unreported_tokens() -> None:
    items, errs = turn_telemetry.build_turn_items_split(
        [],
        turn_tokens={"input": 100, "output": 20},
        turn_wall_seconds=1.5,
        turn_cost={"amount": "0.002", "currency": "USD"},
    )
    assert errs == 0
    assert items == [
        {
            "item_id": "unattributed",
            "step_count": 0,
            "tokens": {"input": 100, "output": 20},
            "wall_seconds": 1.5,
            "cost": {"amount": "0.002", "currency": "USD"},
        }
    ]
    assert "total" not in items[0]["tokens"]
    assert "cache_read" not in items[0]["tokens"]

    # When no tokens, wall_seconds, or cost are reported, omit them completely.
    minimal_items, minimal_errs = turn_telemetry.build_turn_items_split([])
    assert minimal_errs == 0
    assert minimal_items == [{"item_id": "unattributed", "step_count": 0}]


def test_build_turn_items_split_reconciles_positive_and_negative_residuals() -> None:
    # Positive residual: steps sum to less than turn totals -> residual lands in unattributed.
    steps = [
        {
            "item_id": "unattributed",
            "tokens_input": 100,
            "tokens_output": 10,
            "duration_seconds": 1.0,
            "cost_amount": "0.01",
            "cost_currency": "USD",
        },
        {
            "item_id": "E-01",
            "tokens_input": 300,
            "tokens_output": 40,
            "duration_seconds": 2.5,
            "cost_amount": "0.05",
            "cost_currency": "USD",
        },
        {
            "item_id": "E-99",  # unknown -> unattributed (1 transition)
            "tokens_input": 50,
            "tokens_output": 5,
            "duration_seconds": 0.5,
            "cost_amount": "0.005",
            "cost_currency": "USD",
        },
        {
            "item_id": "E-99",  # same unknown ID -> still 1 transition, not 2
            "tokens_input": 50,
            "tokens_output": 5,
            "duration_seconds": 0.5,
            "cost_amount": "0.005",
            "cost_currency": "USD",
        },
    ]
    items, errs = turn_telemetry.build_turn_items_split(
        steps,
        known_item_ids={"E-01", "V-01"},
        turn_tokens={"input": 520, "output": 65},
        turn_wall_seconds=5.0,
        turn_cost={"amount": "0.08", "currency": "USD"},
    )
    assert errs == 1
    by_id = {row["item_id"]: row for row in items}
    assert set(by_id.keys()) == {"unattributed", "E-01"}
    assert by_id["E-01"]["step_count"] == 1
    assert by_id["unattributed"]["step_count"] == 3
    assert by_id["E-01"]["tokens"] == {"input": 300, "output": 40}
    assert by_id["unattributed"]["tokens"] == {"input": 220, "output": 25}
    assert by_id["E-01"]["wall_seconds"] == pytest.approx(2.5)
    assert by_id["unattributed"]["wall_seconds"] == pytest.approx(2.5)
    assert by_id["E-01"]["cost"] == {"amount": "0.05", "currency": "USD"}
    assert by_id["unattributed"]["cost"] == {"amount": "0.03", "currency": "USD"}
    assert sum(Decimal(r["cost"]["amount"]) for r in items) == Decimal("0.08")

    # Mild negative residual absorbed safely by unattributed_raw (unattributed_raw + residual >= 0).
    mild_items, _ = turn_telemetry.build_turn_items_split(
        [
            {
                "item_id": "unattributed",
                "tokens_input": 100,
                "duration_seconds": 2.0,
                "cost_amount": "0.05",
                "cost_currency": "USD",
            },
            {
                "item_id": "E-01",
                "tokens_input": 200,
                "duration_seconds": 3.0,
                "cost_amount": "0.10",
                "cost_currency": "USD",
            },
        ],
        turn_tokens={"input": 250},
        turn_wall_seconds=4.0,
        turn_cost={"amount": "0.12", "currency": "USD"},
    )
    mild_by_id = {r["item_id"]: r for r in mild_items}
    assert mild_by_id["E-01"]["tokens"]["input"] == 200
    assert mild_by_id["unattributed"]["tokens"]["input"] == 50
    assert mild_by_id["E-01"]["wall_seconds"] == pytest.approx(3.0)
    assert mild_by_id["unattributed"]["wall_seconds"] == pytest.approx(1.0)
    assert mild_by_id["E-01"]["cost"]["amount"] == "0.1"
    assert mild_by_id["unattributed"]["cost"]["amount"] == "0.02"

    # Severe negative residual: attributed items alone exceed turn total -> charge full metric
    # turn total to unattributed and 0 to attributed items so no negative values ever appear.
    severe_items, explicit_errs = turn_telemetry.build_turn_items_split(
        [
            {
                "item_id": "E-01",
                "tokens_input": 400,
                "duration_seconds": 6.0,
                "cost_amount": "0.50",
                "cost_currency": "USD",
            },
            {
                "item_id": "E-02",
                "tokens_input": 300,
                "duration_seconds": 4.0,
                "cost_amount": "0.30",
                "cost_currency": "USD",
            },
        ],
        turn_tokens={"input": 500},
        turn_wall_seconds=5.0,
        turn_cost={"amount": "0.40", "currency": "USD"},
        attribution_errors=4,
    )
    assert explicit_errs == 4
    sev_by_id = {r["item_id"]: r for r in severe_items}
    assert sev_by_id["E-01"]["tokens"]["input"] == 0
    assert sev_by_id["E-02"]["tokens"]["input"] == 0
    assert sev_by_id["unattributed"]["tokens"]["input"] == 500
    assert sev_by_id["unattributed"]["step_count"] == 0
    assert sev_by_id["E-01"]["wall_seconds"] == 0.0
    assert sev_by_id["E-02"]["wall_seconds"] == 0.0
    assert sev_by_id["unattributed"]["wall_seconds"] == pytest.approx(5.0)
    assert sev_by_id["E-01"]["cost"] == {"amount": "0", "currency": "USD"}
    assert sev_by_id["E-02"]["cost"] == {"amount": "0", "currency": "USD"}
    assert sev_by_id["unattributed"]["cost"] == {"amount": "0.4", "currency": "USD"}
    assert all(r["tokens"]["input"] >= 0 for r in severe_items)
    assert all(r["wall_seconds"] >= 0 for r in severe_items)
    assert all(Decimal(r["cost"]["amount"]) >= 0 for r in severe_items)


def test_build_turn_items_split_priced_cost_source_and_fallback() -> None:
    # Era B (after 2026-08-29T05:38:43Z): input $5.50/Mtok, output $27.50/Mtok, cache $0.55/Mtok.
    # Step 1 (E-01): 100k in ($0.55) + 20k out ($0.55) = $1.10
    # Step 2 (E-02): 200k in ($1.10) + 10k out ($0.275) = $1.375
    # Sum = $2.475; turn_cost = $2.48 -> $0.005 residual to unattributed.
    priced_steps = [
        {
            "item_id": "E-01",
            "at": "2026-09-01T10:00:00Z",
            "tokens_input": 100_000,
            "tokens_output": 20_000,
            "tokens_cache_read": 0,
        },
        {
            "item_id": "E-02",
            "at": "2026-09-01T10:01:00Z",
            "tokens_input": 200_000,
            "tokens_output": 10_000,
            "tokens_cache_read": 0,
        },
    ]
    items, errs = turn_telemetry.build_turn_items_split(
        priced_steps,
        turn_cost={"amount": "2.48", "currency": "USD"},
        cost_source="priced",
        price_schedule=run_analytics_pricing.MEASURED_SCHEDULE,
        started_at="2026-09-01T10:00:00Z",
    )
    assert errs == 0
    by_id = {r["item_id"]: r for r in items}
    assert by_id["E-01"]["cost"] == {"amount": "1.1", "currency": "USD"}
    assert by_id["E-02"]["cost"] == {"amount": "1.375", "currency": "USD"}
    assert by_id["unattributed"]["cost"] == {"amount": "0.005", "currency": "USD"}
    assert sum(Decimal(r["cost"]["amount"]) for r in items) == Decimal("2.48")

    # When per-step tokens are unavailable under cost_source="priced", charge full turn cost
    # to unattributed without inventing unmeasured per-item shares.
    no_tok_steps = [
        {"item_id": "E-01", "step_type": "tool"},
        {"item_id": "E-02", "step_type": "tool"},
    ]
    fallback_items, _ = turn_telemetry.build_turn_items_split(
        no_tok_steps,
        turn_cost={"amount": "1.25", "currency": "USD"},
        cost_source="priced",
        started_at="2026-09-01T10:00:00Z",
    )
    fb_by_id = {r["item_id"]: r for r in fallback_items}
    assert fb_by_id["E-01"]["cost"] == {"amount": "0", "currency": "USD"}
    assert fb_by_id["E-02"]["cost"] == {"amount": "0", "currency": "USD"}
    assert fb_by_id["unattributed"]["cost"] == {"amount": "1.25", "currency": "USD"}


# --- E-03 / AC-03: Canonical decimal formatting and offline .aw/config/ currency conversion ------


@pytest.mark.core
def test_format_canonical_decimal_and_normalize_money_amount() -> None:
    assert turn_telemetry.format_canonical_decimal(5e-05) == "0.00005"
    assert turn_telemetry.format_canonical_decimal(1.50) == "1.5"
    assert turn_telemetry.format_canonical_decimal("1.5000") == "1.5"
    assert turn_telemetry.format_canonical_decimal(0.0) == "0"
    assert turn_telemetry.format_canonical_decimal(Decimal("-0.0")) == "0"
    assert turn_telemetry.format_canonical_decimal(100.0) == "100"
    assert turn_telemetry.format_canonical_decimal(Decimal("1E-7")) == "0.0000001"
    assert turn_telemetry.format_canonical_decimal(None) is None
    assert turn_telemetry.format_canonical_decimal("") is None
    assert turn_telemetry.format_canonical_decimal("   ") is None
    assert turn_telemetry.format_canonical_decimal(True) is None
    assert turn_telemetry.format_canonical_decimal(False) is None

    for valid in ("0", "1", "100", "0.00005", "1.5"):
        assert turn_telemetry.CANONICAL_DECIMAL_RE.match(valid) is not None
    for invalid in ("1.50", "00", "01", "5e-05", "-1", ".5", "1.", "1.5\n"):
        assert turn_telemetry.CANONICAL_DECIMAL_RE.match(invalid) is None

    for bad_val in (-0.01, float("nan"), float("inf"), "not-a-number"):
        with pytest.raises(ValueError):
            turn_telemetry.format_canonical_decimal(bad_val)

    assert turn_telemetry.normalize_money_amount(5e-05, "USD") == {
        "amount": "0.00005",
        "currency": "USD",
    }
    assert turn_telemetry.normalize_money_amount("1.50", "EUR") == {
        "amount": "1.5",
        "currency": "EUR",
    }
    for bad_amt in (None, "", True, False, -1):
        with pytest.raises(ValueError):
            turn_telemetry.normalize_money_amount(bad_amt, "USD")
    for bad_cur in ("usd", "US", "USDD", "USD\n", ""):
        with pytest.raises(ValueError):
            turn_telemetry.normalize_money_amount("1.0", bad_cur)


def test_offline_currency_conversion_project_and_local_config_no_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _forbid_network(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError(
            "network access is forbidden during offline currency conversion"
        )

    monkeypatch.setattr(socket, "create_connection", _forbid_network)
    monkeypatch.setattr(urllib.request, "urlopen", _forbid_network)

    cfg_dir = tmp_path / ".aw" / "config"
    cfg_dir.mkdir(parents=True)
    project_payload = {
        "schema_version": 2,
        "preset": project_schema.Preset.PRIVATE_TARGET.value,
        turn_telemetry.CURRENCY_RATES_CONFIG_KEY: {
            "USD->EUR": {
                "rate": "0.92",
                "source": "ECB reference rate",
                "date": "2026-12-28",
            },
            "GBP->EUR": {
                "rate": "1.18",
                "source": "ECB reference rate",
                "date": "2026-12-28",
            },
        },
    }
    (cfg_dir / "project.json").write_text(
        json.dumps(project_payload, indent=2), encoding="utf-8"
    )

    # Confirm project.json key round-trips cleanly through project_schema.parse_portable_policy.
    parsed_policy = project_schema.parse_portable_policy(project_payload)
    assert turn_telemetry.CURRENCY_RATES_CONFIG_KEY in parsed_policy.to_dict()

    rates = turn_telemetry.load_currency_exchange_rates(tmp_path)
    assert "USD->EUR" in rates
    assert rates["USD->EUR"] == turn_telemetry.ExchangeRate(
        from_currency="USD",
        to_currency="EUR",
        rate="0.92",
        source="ECB reference rate",
        date="2026-12-28",
    )

    # Cross-currency conversion uses exact Decimal multiplication and names rate, source, date.
    conv = turn_telemetry.convert_money_amount(
        {"amount": "2.5", "currency": "USD"}, "EUR", rates
    )
    assert conv == {
        "amount": "2.3",
        "currency": "EUR",
        "converted": True,
        "rate": "0.92",
        "source": "ECB reference rate",
        "date": "2026-12-28",
    }

    small_conv = turn_telemetry.convert_money_amount(
        {"amount": "0.00005", "currency": "USD"}, "EUR", rates
    )
    assert small_conv["amount"] == "0.000046"
    assert small_conv["converted"] is True

    # Same-currency identity returns converted=False without needing a rate entry.
    ident = turn_telemetry.convert_money_amount(
        {"amount": "1.50", "currency": "USD"}, "USD", {}
    )
    assert ident == {"amount": "1.5", "currency": "USD", "converted": False}

    # local.json runtime_overrides and top-level override project.json.
    (cfg_dir / "local.json").write_text(
        json.dumps(
            {
                "runtime_overrides": {
                    turn_telemetry.CURRENCY_RATES_CONFIG_KEY: {
                        "USD->EUR": {
                            "rate": "0.95",
                            "source": "local override",
                            "date": "2026-12-29",
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    overridden = turn_telemetry.load_currency_exchange_rates(tmp_path)
    assert overridden["USD->EUR"].rate == "0.95"
    assert overridden["USD->EUR"].source == "local override"
    assert overridden["GBP->EUR"].rate == "1.18"


def test_offline_currency_refusals_missing_malformed_and_mixed_sum(
    tmp_path: Path,
) -> None:
    # Missing exchange rate pair refused.
    with pytest.raises(turn_telemetry.CurrencyConversionError, match="USD->JPY"):
        turn_telemetry.convert_money_amount(
            {"amount": "10", "currency": "USD"}, "JPY", {}
        )

    # Same-currency sum succeeds without rates.
    same_sum = turn_telemetry.sum_money_amounts(
        [
            {"amount": "1.25", "currency": "USD"},
            {"amount": "0.75", "currency": "USD"},
        ]
    )
    assert same_sum == {"amount": "2", "currency": "USD", "converted": False}

    # Mixed-currency sum without explicit conversion refused.
    with pytest.raises(
        turn_telemetry.CurrencyConversionError, match="mixed currencies"
    ):
        turn_telemetry.sum_money_amounts(
            [
                {"amount": "1.25", "currency": "USD"},
                {"amount": "0.75", "currency": "EUR"},
            ]
        )

    # Mixed-currency sum with target_currency and rates converts cleanly.
    rates = {
        "USD->EUR": turn_telemetry.ExchangeRate(
            from_currency="USD",
            to_currency="EUR",
            rate="0.92",
            source="ECB",
            date="2026-12-28",
        )
    }
    converted_sum = turn_telemetry.sum_money_amounts(
        [
            {"amount": "10", "currency": "USD"},
            {"amount": "0.8", "currency": "EUR"},
        ],
        target_currency="EUR",
        rates=rates,
    )
    assert converted_sum["amount"] == "10"
    assert converted_sum["currency"] == "EUR"
    assert converted_sum["converted"] is True
    assert converted_sum["rate"] == "0.92"
    assert converted_sum["source"] == "ECB"
    assert converted_sum["date"] == "2026-12-28"

    # Malformed config entries fail closed with CurrencyConversionError.
    bad_configs: list[dict[str, Any]] = [
        {"usd->EUR": {"rate": "0.92", "source": "ECB", "date": "2026-12-28"}},
        {"USD->EUR": {"rate": 0.92, "source": "ECB", "date": "2026-12-28"}},  # float
        {"USD->EUR": {"rate": True, "source": "ECB", "date": "2026-12-28"}},  # bool
        {"USD->EUR": {"rate": "0", "source": "ECB", "date": "2026-12-28"}},  # zero
        {"USD->EUR": {"rate": "-0.5", "source": "ECB", "date": "2026-12-28"}},  # neg
        {"USD->EUR": {"rate": "1e-2", "source": "ECB", "date": "2026-12-28"}},  # sci
        {"USD->EUR": {"rate": "0.92", "source": "", "date": "2026-12-28"}},  # empty src
        {
            "USD->EUR": {"rate": "0.92", "source": "ECB", "date": "2026-02-30"}
        },  # bad cal
        {
            "USD->EUR": {"rate": "0.92", "source": "ECB", "date": "2026/12/28"}
        },  # bad fmt
    ]
    for idx, bad_rates in enumerate(bad_configs):
        repo_dir = tmp_path / f"bad_{idx}"
        cfg = repo_dir / ".aw" / "config"
        cfg.mkdir(parents=True)
        (cfg / "project.json").write_text(
            json.dumps({turn_telemetry.CURRENCY_RATES_CONFIG_KEY: bad_rates}),
            encoding="utf-8",
        )
        with pytest.raises(turn_telemetry.CurrencyConversionError):
            turn_telemetry.load_currency_exchange_rates(repo_dir)

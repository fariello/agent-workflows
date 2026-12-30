"""Tests for op: turn schema, R-08 privacy validation, replay, and SQLite cache tables.

Implements verification for IPD 20yuw-hud44 (spec 11dih-koc76 R-01, R-03, R-04, R-05, R-08).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import leak_sanitizer as leak_mod
from agent_workflows import turn_telemetry


pytestmark = pytest.mark.core


_SYNTH_SESSION_LEAK = "ses_" + "9876543210abcdef"
_SYNTH_HOME_LEAK = "/home/" + "realperson/secret/project"
_SYNTH_WIN_LEAK = "C:" + "\\Users\\realperson\\repo"


def _make_ctx(repo: Path) -> Any:
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"
    (records_root / "meta").mkdir(parents=True, exist_ok=True)
    (records_root / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (records_root / "specs" / "pending").mkdir(parents=True, exist_ok=True)
    (records_root / "backlog" / "open").mkdir(parents=True, exist_ok=True)
    (records_root / "prompts" / "pending").mkdir(parents=True, exist_ok=True)
    (records_root / "research" / "active").mkdir(parents=True, exist_ok=True)
    state_root.mkdir(parents=True, exist_ok=True)
    return type(
        "Ctx",
        (),
        {
            "repo_root": repo,
            "logical_roots": {"records": records_root, "state": state_root},
        },
    )()


def _create_event(
    id6: str,
    *,
    artifact_type: str = "ipd",
    status: str = "approved",
    path: Optional[str] = None,
) -> Dict[str, Any]:
    default_paths = {
        "ipd": f"plans/pending/20261229-turnrecord-01-{id6}-sample.ipd.md",
        "spec": f"specs/pending/20261229-specturnrec-01-{id6}-sample.spec.md",
        "backlog": f"backlog/open/20261229-{id6}-sample.backlog.md",
        "prompt": f"prompts/pending/20261229-{id6}-sample.prompt.md",
        "research": f"research/active/20261229-{id6}-sample.research.md",
    }
    return {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-29T10:00:00Z",
        "actor": {"tool": "aw"},
        "op": "create",
        "path": path or default_paths[artifact_type],
        "fields": {
            "id": id6,
            "type": artifact_type,
            "status": status,
            "title": f"Sample {artifact_type} {id6}",
        },
    }


def _turn_payload(
    *,
    run_id: str = "run-20261229T100000Z-100",
    item_position: int = 1,
    attempt: int = 1,
    turn_role: str = "execute",
    turn_index: int = 1,
    host: str = "oc",
    started_at: str = "2026-12-29T10:00:00Z",
    ended_at: Optional[str] = "2026-12-29T10:01:00Z",
    wall_seconds: Optional[Any] = 60.0,
    step_count: int = 3,
    outcome: str = "succeeded",
    attribution: str = "self-reported",
    attribution_errors: int = 0,
    model: Optional[str] = "anthropic/claude-sonnet-4",
    requested_model: Optional[str] = "anthropic/claude-sonnet-4",
    variant: Optional[str] = "high",
    tokens: Optional[Dict[str, Any]] = None,
    cost: Optional[Dict[str, Any]] = None,
    cost_source: Optional[str] = "host-recorded",
    price_rate_set: Optional[str] = None,
    items: Optional[List[Dict[str, Any]]] = None,
    include_defaults: bool = True,
) -> Dict[str, Any]:
    if include_defaults and tokens is None:
        tokens = {"input": 1000, "output": 250, "cache_read": 500, "total": 1750}
    if include_defaults and cost is None:
        cost = {"amount": "0.0125", "currency": "USD"}
    if items is None:
        if include_defaults:
            items = [
                {
                    "item_id": "E-01",
                    "step_count": 2,
                    "tokens": {
                        "input": 700,
                        "output": 200,
                        "cache_read": 400,
                        "total": 1300,
                    },
                    "cost": {"amount": "0.01", "currency": "USD"},
                    "wall_seconds": 40.0,
                },
                {
                    "item_id": "unattributed",
                    "step_count": 1,
                    "tokens": {
                        "input": 300,
                        "output": 50,
                        "cache_read": 100,
                        "total": 450,
                    },
                    "cost": {"amount": "0.0025", "currency": "USD"},
                    "wall_seconds": 20.0,
                },
            ]
        else:
            items = [{"item_id": "unattributed", "step_count": step_count}]

    ev: Dict[str, Any] = {
        "op": "turn",
        "run_id": run_id,
        "item_position": item_position,
        "attempt": attempt,
        "turn_role": turn_role,
        "turn_index": turn_index,
        "host": host,
        "started_at": started_at,
        "step_count": step_count,
        "outcome": outcome,
        "items": items,
        "attribution": attribution,
        "attribution_errors": attribution_errors,
    }
    if model is not None:
        ev["model"] = model
    if requested_model is not None:
        ev["requested_model"] = requested_model
    if variant is not None:
        ev["variant"] = variant
    if ended_at is not None:
        ev["ended_at"] = ended_at
    if wall_seconds is not None:
        ev["wall_seconds"] = wall_seconds
    if tokens is not None:
        ev["tokens"] = tokens
    if cost is not None:
        ev["cost"] = cost
    if cost_source is not None:
        ev["cost_source"] = cost_source
    if price_rate_set is not None:
        ev["price_rate_set"] = price_rate_set
    return ev


def _turn_envelope(
    payload: Dict[str, Any],
    *,
    seq: int = 2,
    append: int = 2,
    at: str = "2026-12-29T10:01:05Z",
    actor: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    ev = {
        "v": 1,
        "seq": seq,
        "append": append,
        "at": at,
        "actor": actor if actor is not None else {"tool": "oc_runipd"},
    }
    ev.update(payload)
    return ev


def _write_log(records_root: Path, id6: str, events: List[Dict[str, Any]]) -> Path:
    log_path = records_root / "meta" / f"{id6}.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        "".join(meta.encode_event(e) for e in events),
        encoding="utf-8",
    )
    return log_path


# --------------------------------------------------------------------------------------
# E-01 / V-01: Op registration, constants, artifact types, and actor rules
# --------------------------------------------------------------------------------------


def test_turn_op_registration_constants_and_schema() -> None:
    assert meta.RESERVED_OPS == ()
    assert "turn" in meta.COVERED_OPS
    assert "turn" in meta.OP_PAYLOAD_SCHEMAS
    assert meta.TURN_ARTIFACT_TYPES == frozenset(
        ("ipd", "spec", "backlog", "prompt", "research")
    )
    assert meta.TURN_OUTCOMES == frozenset(
        ("succeeded", "failed", "refused", "stalled", "interrupted")
    )
    assert meta.TURN_COST_SOURCES == frozenset(("host-recorded", "priced"))
    assert meta.TURN_TOKEN_KEYS == frozenset(
        ("input", "output", "cache_read", "cache_write", "reasoning", "total")
    )
    assert meta.OP_PAYLOAD_SCHEMAS["turn"] == {
        "run_id": (str, True),
        "item_position": (int, True),
        "attempt": (int, True),
        "turn_role": (str, True),
        "turn_index": (int, True),
        "host": (str, True),
        "started_at": (str, True),
        "step_count": (int, True),
        "outcome": (str, True),
        "items": (list, True),
        "attribution": (str, True),
        "attribution_errors": (int, True),
        "model": (str, False),
        "requested_model": (str, False),
        "variant": (str, False),
        "ended_at": (str, False),
        "wall_seconds": ((int, float), False),
        "tokens": (dict, False),
        "cost": (dict, False),
        "cost_source": (str, False),
        "price_rate_set": (str, False),
    }


@pytest.mark.parametrize(
    "artifact_type",
    ["ipd", "spec", "backlog", "prompt", "research"],
)
def test_turn_accepted_on_all_five_queueable_artifact_types(artifact_type: str) -> None:
    ev = _turn_envelope(_turn_payload())
    meta.validate_event(ev, artifact_type=artifact_type)


@pytest.mark.parametrize(
    "artifact_type",
    ["release", "walkthrough", "roadmap", "adhoc-prompt", "unknown"],
)
def test_turn_refused_on_non_queueable_and_unknown_artifact_types(
    artifact_type: str,
) -> None:
    ev = _turn_envelope(_turn_payload())
    with pytest.raises(ValueError, match="not allowed for artifact_type"):
        meta.validate_event(ev, artifact_type=artifact_type)


def test_turn_actor_tool_required_and_actor_model_forbidden() -> None:
    valid_ev = _turn_envelope(_turn_payload(), actor={"tool": "agy_runipd"})
    meta.validate_event(valid_ev, artifact_type="ipd")

    ev_with_actor_model = _turn_envelope(
        _turn_payload(),
        actor={"tool": "oc_runipd", "model": "anthropic/claude-sonnet-4"},
    )
    with pytest.raises(ValueError, match="forbids 'actor.model'"):
        meta.validate_event(ev_with_actor_model, artifact_type="ipd")

    ev_blank_tool = _turn_envelope(_turn_payload(), actor={"tool": "   "})
    with pytest.raises(ValueError, match="actor.tool"):
        meta.validate_event(ev_blank_tool, artifact_type="ipd")

    ev_untrimmed_tool = _turn_envelope(_turn_payload(), actor={"tool": " oc_runipd "})
    with pytest.raises(ValueError, match="non-empty trimmed"):
        meta.validate_event(ev_untrimmed_tool, artifact_type="ipd")


@pytest.mark.parametrize("role", turn_telemetry.TURN_ROLES)
def test_turn_accepts_every_canonical_turn_role(role: str) -> None:
    ev = _turn_envelope(_turn_payload(turn_role=role))
    meta.validate_event(ev, artifact_type="ipd")


def test_turn_rejects_unknown_role_and_outcome() -> None:
    with pytest.raises(ValueError, match="invalid turn_role"):
        meta.validate_event(
            _turn_envelope(_turn_payload(turn_role="bogus-role")),
            artifact_type="ipd",
        )
    with pytest.raises(ValueError, match="invalid outcome"):
        meta.validate_event(
            _turn_envelope(_turn_payload(outcome="cancelled")),
            artifact_type="ipd",
        )


# --------------------------------------------------------------------------------------
# E-02 / V-02: Numeric, timestamp, currency, item split, duplicate, and R-08 validation
# --------------------------------------------------------------------------------------


def test_turn_optional_fields_absent_vs_empty_or_null() -> None:
    minimal = _turn_envelope(
        _turn_payload(
            outcome="interrupted",
            step_count=0,
            model=None,
            requested_model=None,
            variant=None,
            ended_at=None,
            wall_seconds=None,
            tokens=None,
            cost=None,
            cost_source=None,
            price_rate_set=None,
            include_defaults=False,
        )
    )
    meta.validate_event(minimal, artifact_type="ipd")

    # Empty optional metadata strings or None values must be refused.
    for opt_key in ("model", "requested_model", "variant"):
        bad_empty = _turn_envelope(_turn_payload())
        bad_empty[opt_key] = ""
        with pytest.raises(ValueError, match="non-empty trimmed string"):
            meta.validate_event(bad_empty, artifact_type="ipd")

        bad_null = _turn_envelope(_turn_payload())
        bad_null[opt_key] = None
        with pytest.raises(ValueError, match="omitted rather than null"):
            meta.validate_event(bad_null, artifact_type="ipd")

    # Empty tokens dict must be refused.
    bad_empty_tokens = _turn_envelope(
        _turn_payload(
            tokens={},
            items=[
                {
                    "item_id": "unattributed",
                    "step_count": 3,
                    "tokens": {},
                    "cost": {"amount": "0.0125", "currency": "USD"},
                    "wall_seconds": 60.0,
                }
            ],
            include_defaults=False,
            cost={"amount": "0.0125", "currency": "USD"},
            cost_source="host-recorded",
        )
    )
    with pytest.raises(ValueError, match="omitted rather than an empty dict"):
        meta.validate_event(bad_empty_tokens, artifact_type="ipd")


def test_turn_booleans_nan_infinity_and_wall_seconds_reconciliation() -> None:
    # Booleans masquerading as ints or floats must be refused.
    for int_field in (
        "item_position",
        "attempt",
        "turn_index",
        "step_count",
        "attribution_errors",
    ):
        ev = _turn_envelope(_turn_payload())
        ev[int_field] = True
        with pytest.raises(ValueError, match="not bool"):
            meta.validate_event(ev, artifact_type="ipd")

    ev_bool_ws = _turn_envelope(_turn_payload(wall_seconds=True))
    with pytest.raises(ValueError, match="not bool"):
        meta.validate_event(ev_bool_ws, artifact_type="ipd")

    # Non-finite or negative wall_seconds refused.
    for bad_ws in (float("nan"), float("inf"), float("-inf"), -0.1):
        ev = _turn_envelope(_turn_payload(wall_seconds=bad_ws))
        with pytest.raises(ValueError, match="finite non-negative"):
            meta.validate_event(ev, artifact_type="ipd")

    # wall_seconds without ended_at refused.
    ev_ws_no_end = _turn_envelope(
        _turn_payload(
            ended_at=None,
            wall_seconds=10.0,
            tokens=None,
            cost=None,
            cost_source=None,
            include_defaults=False,
            step_count=1,
            items=[{"item_id": "unattributed", "step_count": 1, "wall_seconds": 10.0}],
        )
    )
    with pytest.raises(ValueError, match="omitted when 'ended_at' is absent"):
        meta.validate_event(ev_ws_no_end, artifact_type="ipd")

    # IEEE-754 float sum 0.1 + 0.2 == 0.30000000000000004 must reconcile against 0.3.
    ev_ieee = _turn_envelope(
        _turn_payload(
            wall_seconds=0.3,
            step_count=2,
            tokens=None,
            cost=None,
            cost_source=None,
            include_defaults=False,
            items=[
                {"item_id": "E-01", "step_count": 1, "wall_seconds": 0.1},
                {"item_id": "unattributed", "step_count": 1, "wall_seconds": 0.2},
            ],
        )
    )
    meta.validate_event(ev_ieee, artifact_type="ipd")

    # Material wall_seconds mismatch must be refused.
    ev_ws_mismatch = _turn_envelope(
        _turn_payload(
            wall_seconds=0.5,
            step_count=2,
            tokens=None,
            cost=None,
            cost_source=None,
            include_defaults=False,
            items=[
                {"item_id": "E-01", "step_count": 1, "wall_seconds": 0.1},
                {"item_id": "unattributed", "step_count": 1, "wall_seconds": 0.2},
            ],
        )
    )
    with pytest.raises(ValueError, match="wall_seconds sum"):
        meta.validate_event(ev_ws_mismatch, artifact_type="ipd")


def test_turn_utc_timestamp_comparison_handles_mixed_z_and_plus_zero() -> None:
    # Equal instants where raw lexicographic '+' < 'Z' would falsely reject.
    meta.validate_event(
        _turn_envelope(
            _turn_payload(
                started_at="2026-12-29T10:00:00Z",
                ended_at="2026-12-29T10:00:00+00:00",
                wall_seconds=0.0,
                step_count=0,
                tokens=None,
                cost=None,
                cost_source=None,
                include_defaults=False,
                items=[
                    {"item_id": "unattributed", "step_count": 0, "wall_seconds": 0.0}
                ],
            )
        ),
        artifact_type="ipd",
    )

    # ended_at earlier than started_at where raw lexicographic 'Z' > '.' would falsely accept.
    with pytest.raises(ValueError, match="must be >= 'started_at'"):
        meta.validate_event(
            _turn_envelope(
                _turn_payload(
                    started_at="2026-12-29T10:00:00.500+00:00",
                    ended_at="2026-12-29T10:00:00Z",
                )
            ),
            artifact_type="ipd",
        )

    # Non-UTC offset refused.
    with pytest.raises(ValueError, match="must be in UTC"):
        meta.validate_event(
            _turn_envelope(_turn_payload(started_at="2026-12-29T10:00:00+02:00")),
            artifact_type="ipd",
        )

    # Invalid calendar date refused.
    with pytest.raises(ValueError, match="valid calendar ISO-8601"):
        meta.validate_event(
            _turn_envelope(_turn_payload(started_at="2026-02-30T10:00:00Z")),
            artifact_type="ipd",
        )


def test_turn_canonical_decimal_currency_and_cost_source_invariants() -> None:
    # Exact small decimal (5e-05 formatted canonically) + priced with price_rate_set.
    priced_ev = _turn_envelope(
        _turn_payload(
            step_count=2,
            tokens=None,
            wall_seconds=None,
            ended_at=None,
            include_defaults=False,
            cost={"amount": "0.00005", "currency": "USD"},
            cost_source="priced",
            price_rate_set="anthropic-2026-01",
            items=[
                {
                    "item_id": "V-01",
                    "step_count": 1,
                    "cost": {"amount": "0.00002", "currency": "USD"},
                },
                {
                    "item_id": "unattributed",
                    "step_count": 1,
                    "cost": {"amount": "0.00003", "currency": "USD"},
                },
            ],
        )
    )
    meta.validate_event(priced_ev, artifact_type="ipd")

    # Bad amount encodings: float, scientific notation, trailing zero, negative.
    for bad_amount in (0.05, "5e-05", "1.50", "0.0", "-0.01", "01"):
        ev = _turn_envelope(
            _turn_payload(
                step_count=1,
                tokens=None,
                wall_seconds=None,
                ended_at=None,
                include_defaults=False,
                cost={"amount": bad_amount, "currency": "USD"},
                cost_source="host-recorded",
                items=[
                    {
                        "item_id": "unattributed",
                        "step_count": 1,
                        "cost": {"amount": bad_amount, "currency": "USD"},
                    }
                ],
            )
        )
        with pytest.raises(ValueError, match="canonical non-negative base-10"):
            meta.validate_event(ev, artifact_type="ipd")

    # Invalid ISO 4217 currency codes refused.
    for bad_cur in ("usd", "US", "USDD", "$"):
        ev = _turn_envelope(
            _turn_payload(
                step_count=1,
                tokens=None,
                wall_seconds=None,
                ended_at=None,
                include_defaults=False,
                cost={"amount": "1", "currency": bad_cur},
                cost_source="host-recorded",
                items=[
                    {
                        "item_id": "unattributed",
                        "step_count": 1,
                        "cost": {"amount": "1", "currency": bad_cur},
                    }
                ],
            )
        )
        with pytest.raises(ValueError, match="ISO 4217"):
            meta.validate_event(ev, artifact_type="ipd")

    # host-recorded forbids price_rate_set; priced requires price_rate_set.
    with pytest.raises(ValueError, match="forbids 'price_rate_set'"):
        meta.validate_event(
            _turn_envelope(_turn_payload(price_rate_set="rate-v1")),
            artifact_type="ipd",
        )
    with pytest.raises(ValueError, match="requires 'price_rate_set'"):
        meta.validate_event(
            _turn_envelope(_turn_payload(cost_source="priced", price_rate_set=None)),
            artifact_type="ipd",
        )

    # Currency mismatch between turn cost and item cost refused.
    ev_cur_mismatch = _turn_envelope(
        _turn_payload(
            step_count=1,
            tokens=None,
            wall_seconds=None,
            ended_at=None,
            include_defaults=False,
            cost={"amount": "1", "currency": "USD"},
            cost_source="host-recorded",
            items=[
                {
                    "item_id": "unattributed",
                    "step_count": 1,
                    "cost": {"amount": "1", "currency": "EUR"},
                }
            ],
        )
    )
    with pytest.raises(ValueError, match="must match turn cost.currency"):
        meta.validate_event(ev_cur_mismatch, artifact_type="ipd")

    # Cost sum mismatch refused.
    ev_cost_mismatch = _turn_envelope(
        _turn_payload(
            step_count=2,
            tokens=None,
            wall_seconds=None,
            ended_at=None,
            include_defaults=False,
            cost={"amount": "0.05", "currency": "USD"},
            cost_source="host-recorded",
            items=[
                {
                    "item_id": "E-01",
                    "step_count": 1,
                    "cost": {"amount": "0.02", "currency": "USD"},
                },
                {
                    "item_id": "unattributed",
                    "step_count": 1,
                    "cost": {"amount": "0.02", "currency": "USD"},
                },
            ],
        )
    )
    with pytest.raises(ValueError, match="cost sum"):
        meta.validate_event(ev_cost_mismatch, artifact_type="ipd")


def test_turn_items_key_and_reconciliation_invariants() -> None:
    # Empty items refused.
    with pytest.raises(ValueError, match="non-empty list"):
        meta.validate_event(
            _turn_envelope(_turn_payload(items=[])),
            artifact_type="ipd",
        )

    # Duplicate item_id refused.
    with pytest.raises(ValueError, match="duplicate item_id"):
        meta.validate_event(
            _turn_envelope(
                _turn_payload(
                    step_count=2,
                    tokens=None,
                    cost=None,
                    cost_source=None,
                    wall_seconds=None,
                    ended_at=None,
                    include_defaults=False,
                    items=[
                        {"item_id": "E-01", "step_count": 1},
                        {"item_id": "E-01", "step_count": 1},
                    ],
                )
            ),
            artifact_type="ipd",
        )

    # Invalid item_id refused.
    with pytest.raises(ValueError, match="must be 'E-\\*', 'V-\\*', or 'unattributed'"):
        meta.validate_event(
            _turn_envelope(
                _turn_payload(
                    step_count=1,
                    tokens=None,
                    cost=None,
                    cost_source=None,
                    wall_seconds=None,
                    ended_at=None,
                    include_defaults=False,
                    items=[{"item_id": "X-01", "step_count": 1}],
                )
            ),
            artifact_type="ipd",
        )

    # attribution != self-reported refused.
    with pytest.raises(ValueError, match="must be 'self-reported'"):
        meta.validate_event(
            _turn_envelope(_turn_payload(attribution="estimated")),
            artifact_type="ipd",
        )

    # items[].tokens key set mismatch refused.
    with pytest.raises(ValueError, match="tokens keys must match"):
        meta.validate_event(
            _turn_envelope(
                _turn_payload(
                    step_count=1,
                    tokens={"input": 10, "output": 5},
                    cost=None,
                    cost_source=None,
                    wall_seconds=None,
                    ended_at=None,
                    include_defaults=False,
                    items=[
                        {
                            "item_id": "unattributed",
                            "step_count": 1,
                            "tokens": {"input": 10},
                        }
                    ],
                )
            ),
            artifact_type="ipd",
        )

    # Token sum mismatch refused.
    with pytest.raises(ValueError, match="tokens.input sum"):
        meta.validate_event(
            _turn_envelope(
                _turn_payload(
                    step_count=1,
                    tokens={"input": 10, "output": 5},
                    cost=None,
                    cost_source=None,
                    wall_seconds=None,
                    ended_at=None,
                    include_defaults=False,
                    items=[
                        {
                            "item_id": "unattributed",
                            "step_count": 1,
                            "tokens": {"input": 9, "output": 5},
                        }
                    ],
                )
            ),
            artifact_type="ipd",
        )


def test_turn_duplicate_identity_refused_in_batch_append_and_replay(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    ctx = _make_ctx(repo)
    records_root = repo / ".aw" / "records"
    id6 = "11bab-bob11"
    _write_log(records_root, id6, [_create_event(id6)])

    t1 = _turn_envelope(_turn_payload(turn_index=1), seq=2, append=2)
    t1_dup = _turn_envelope(_turn_payload(turn_index=1), seq=3, append=2)

    # 1. Intra-batch duplicate refused by validate_new_events.
    with pytest.raises(ValueError, match="duplicate turn identity in batch"):
        meta.validate_new_events(
            "ipd",
            [t1, t1_dup],
            records_root=records_root,
            repo_root=repo,
        )

    # 2. First append succeeds; duplicate append refused before modifying meta/<id6>.jsonl.
    res = meta.append(
        id6,
        [_turn_payload(turn_index=1)],
        project_context=ctx,
        actor={"tool": "oc_runipd"},
    )
    assert res["committed"] is True
    log_before = (records_root / "meta" / f"{id6}.jsonl").read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="duplicate turn identity in log"):
        meta.append(
            id6,
            [_turn_payload(turn_index=1)],
            project_context=ctx,
            actor={"tool": "oc_runipd"},
        )
    assert (records_root / "meta" / f"{id6}.jsonl").read_text(
        encoding="utf-8"
    ) == log_before

    # 3. Direct replay() refuses duplicate turn identity across lines.
    with pytest.raises(ValueError, match="duplicate turn identity in log"):
        meta.replay(
            id6,
            "ipd",
            [_create_event(id6), t1, t1_dup],
            records_root=records_root,
        )


def test_turn_r08_security_and_privacy_writer_vs_deterministic_replay(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "repo"
    _make_ctx(repo)
    records_root = repo / ".aw" / "records"
    id6 = "11bab-bob11"

    # 1. Forbidden keys at every nesting depth refused by both writer and replay.
    forbidden_cases: List[Dict[str, Any]] = []
    for top_key in (
        "session_id",
        "verify_session_id",
        "argv",
        "prompt_body",
        "tool_io",
    ):
        ev = _turn_envelope(_turn_payload())
        ev[top_key] = "forbidden"
        forbidden_cases.append(ev)

    ev_tok_extra = _turn_envelope(_turn_payload())
    ev_tok_extra["tokens"]["session_id"] = 1
    forbidden_cases.append(ev_tok_extra)

    ev_cost_extra = _turn_envelope(_turn_payload())
    ev_cost_extra["cost"]["session_id"] = "abc"
    forbidden_cases.append(ev_cost_extra)

    ev_item_extra = _turn_envelope(_turn_payload())
    ev_item_extra["items"][0]["tool_io"] = "raw stdout"
    forbidden_cases.append(ev_item_extra)

    ev_item_tok_extra = _turn_envelope(_turn_payload())
    ev_item_tok_extra["items"][0]["tokens"]["extra"] = 1
    forbidden_cases.append(ev_item_tok_extra)

    ev_item_cost_extra = _turn_envelope(_turn_payload())
    ev_item_cost_extra["items"][0]["cost"]["extra"] = "x"
    forbidden_cases.append(ev_item_cost_extra)

    for bad_ev in forbidden_cases:
        with pytest.raises(ValueError):
            meta.validate_new_events(
                "ipd", [bad_ev], records_root=records_root, repo_root=repo
            )
        with pytest.raises(ValueError):
            meta.replay(
                id6, "ipd", [_create_event(id6), bad_ev], records_root=records_root
            )

    # 2. Control chars, bidi overrides, and absolute host paths refused by both writer and replay.
    for bad_str in (
        "bad\x07host",
        "bad\u202ehost",
        _SYNTH_HOME_LEAK,
        _SYNTH_WIN_LEAK,
    ):
        for field in ("host", "model", "requested_model", "variant", "run_id"):
            ev = _turn_envelope(_turn_payload(**{field: bad_str}))
            with pytest.raises(ValueError):
                meta.validate_new_events(
                    "ipd", [ev], records_root=records_root, repo_root=repo
                )
            with pytest.raises(ValueError):
                meta.replay(
                    id6, "ipd", [_create_event(id6), ev], records_root=records_root
                )

    # 3. Writer refuses leak-sanitizer hits (e.g. session ID pattern and machine-local warn token).
    ev_session_leak = _turn_envelope(_turn_payload(model=_SYNTH_SESSION_LEAK))
    with pytest.raises(ValueError, match="leak sanitizer refusal"):
        meta.validate_new_events(
            "ipd", [ev_session_leak], records_root=records_root, repo_root=repo
        )

    # Machine-local warn token refused on writer, but deterministic replay() does NOT run
    # machine-local leak rulesets so committed logs remain cross-machine replayable.
    local_token = "localdevtoken99"
    custom_ruleset = leak_mod.Ruleset(
        fail=dict(leak_mod._FAIL_PATTERNS),
        warn={"derived:localdev": leak_mod.re.compile(local_token)},
    )
    ev_local_word = _turn_envelope(_turn_payload(model=f"provider/{local_token}-v1"))
    with pytest.raises(ValueError, match="leak sanitizer refusal"):
        meta.validate_new_events(
            "ipd",
            [ev_local_word],
            records_root=records_root,
            repo_root=repo,
            ruleset=custom_ruleset,
        )

    monkeypatch.setattr(
        leak_mod,
        "derive_warn_tokens",
        lambda _root: {local_token: "local username"},
    )
    state, _, _, proj = meta.replay(
        id6,
        "ipd",
        [_create_event(id6), ev_local_word],
        records_root=records_root,
    )
    assert state.id6 == id6
    assert len(proj["turns"]) == 1
    assert proj["turns"][0]["model"] == f"provider/{local_token}-v1"


# --------------------------------------------------------------------------------------
# E-03 / V-03: SQLite schema, log_v11 -> log_v12 rebuild, collision defect, queries
# --------------------------------------------------------------------------------------


def test_schema_log_v12_tables_indexes_and_log_v11_rebuild(tmp_path: Path) -> None:
    assert meta.LOADER_VERSION == "log_v12"
    assert len(meta.CACHE_TABLES_4_5A) == 44
    assert list(meta.CACHE_TABLES_4_5A) == sorted(meta.CACHE_TABLES_4_5A)
    assert "turns" in meta.CACHE_TABLES_4_5A
    assert "turn_items" in meta.CACHE_TABLES_4_5A

    repo = tmp_path / "repo"
    _make_ctx(repo)
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"

    # Build a synthetic pre-existing log_v11 index.db without turns or turn_items.
    items = []
    for t in sorted(meta.REGISTRY.keys()):
        field_items = []
        for f in sorted(meta.REGISTRY[t].keys()):
            fdef = meta.REGISTRY[t][f]
            vals = sorted(list(fdef.allowed_values)) if fdef.allowed_values else []
            field_items.append((f, fdef.value_type, fdef.ownership, vals))
        items.append((t, field_items))
    log_v11_hash = hashlib.sha256(
        json.dumps(
            {"version": meta.LAYOUT_VERSION, "loader": "log_v11", "registry": items},
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    db_path = state_root / "index.db"
    conn1 = sqlite3.connect(str(db_path))
    try:
        conn1.executescript(
            """
            CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE artifacts (id6 TEXT PRIMARY KEY);
            """
        )
        conn1.execute(
            "INSERT INTO meta (key, value) VALUES ('schema_hash', ?)",
            (log_v11_hash,),
        )
        conn1.commit()
    finally:
        conn1.close()

    conn2 = meta.open_cache(records_root, state_root)
    try:
        tables = sorted(
            r[0]
            for r in conn2.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        )
        assert tables == sorted(meta.CACHE_TABLES_4_5A)
        assert len(tables) == 44

        turns_info = conn2.execute("PRAGMA table_info(turns)").fetchall()
        assert [r[1] for r in turns_info] == [
            "id6",
            "seq",
            "run_id",
            "item_position",
            "attempt",
            "turn_role",
            "turn_index",
            "host",
            "model",
            "requested_model",
            "variant",
            "started_at",
            "ended_at",
            "wall_seconds",
            "step_count",
            "tokens_input",
            "tokens_output",
            "tokens_cache_read",
            "tokens_cache_write",
            "tokens_reasoning",
            "tokens_total",
            "cost_amount",
            "cost_currency",
            "cost_source",
            "price_rate_set",
            "outcome",
            "attribution_errors",
        ]
        turns_pk = [r[1] for r in sorted(turns_info, key=lambda r: r[5]) if r[5] > 0]
        assert turns_pk == ["id6", "seq"]

        ti_info = conn2.execute("PRAGMA table_info(turn_items)").fetchall()
        assert [r[1] for r in ti_info] == [
            "id6",
            "turn_seq",
            "item_id",
            "step_count",
            "tokens_input",
            "tokens_output",
            "tokens_cache_read",
            "tokens_cache_write",
            "tokens_reasoning",
            "tokens_total",
            "cost_amount",
            "cost_currency",
            "wall_seconds",
        ]
        ti_pk = [r[1] for r in sorted(ti_info, key=lambda r: r[5]) if r[5] > 0]
        assert ti_pk == ["id6", "turn_seq", "item_id"]

        idx_rows = conn2.execute("PRAGMA index_list(turns)").fetchall()
        idx_unique = {r[1]: bool(r[2]) for r in idx_rows}
        assert idx_unique.get("idx_turns_identity") is True
        idx_cols = [
            r[2]
            for r in conn2.execute("PRAGMA index_info(idx_turns_identity)").fetchall()
        ]
        assert idx_cols == [
            "run_id",
            "item_position",
            "attempt",
            "turn_role",
            "turn_index",
        ]

        ti_idx_names = {
            r[1] for r in conn2.execute("PRAGMA index_list(turn_items)").fetchall()
        }
        assert "idx_turn_items_item_id" in ti_idx_names
    finally:
        conn2.close()


def test_sqlite_projection_null_unreported_and_log_removal_cleanup(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    ctx = _make_ctx(repo)
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"
    id6 = "11bab-bob11"

    # Partial token reporting (only input + output; cache_read/cache_write/reasoning/total absent)
    # and absent optional metadata (model/requested_model/variant/ended_at/wall_seconds/cost).
    partial_turn = _turn_envelope(
        _turn_payload(
            outcome="interrupted",
            step_count=1,
            model=None,
            requested_model=None,
            variant=None,
            ended_at=None,
            wall_seconds=None,
            tokens={"input": 120, "output": 30},
            cost=None,
            cost_source=None,
            price_rate_set=None,
            include_defaults=False,
            items=[
                {
                    "item_id": "unattributed",
                    "step_count": 1,
                    "tokens": {"input": 120, "output": 30},
                }
            ],
        ),
        seq=2,
        append=2,
    )
    log_path = _write_log(records_root, id6, [_create_event(id6), partial_turn])

    turns = meta.query_turns(id6=id6, project_context=ctx)
    assert len(turns) == 1
    row = turns[0]
    assert row["model"] is None
    assert row["requested_model"] is None
    assert row["variant"] is None
    assert row["ended_at"] is None
    assert row["wall_seconds"] is None
    assert row["tokens_input"] == 120
    assert row["tokens_output"] == 30
    assert row["tokens_cache_read"] is None
    assert row["tokens_cache_write"] is None
    assert row["tokens_reasoning"] is None
    assert row["tokens_total"] is None
    assert row["cost_amount"] is None
    assert row["cost_currency"] is None
    assert row["cost_source"] is None
    assert row["price_rate_set"] is None

    items = meta.query_turn_items(id6=id6, project_context=ctx)
    assert len(items) == 1
    it_row = items[0]
    assert it_row["item_id"] == "unattributed"
    assert it_row["tokens_input"] == 120
    assert it_row["tokens_output"] == 30
    assert it_row["tokens_cache_read"] is None
    assert it_row["tokens_cache_write"] is None
    assert it_row["tokens_reasoning"] is None
    assert it_row["tokens_total"] is None
    assert it_row["cost_amount"] is None
    assert it_row["cost_currency"] is None
    assert it_row["wall_seconds"] is None

    # Removing the log must delete both turns and turn_items rows on refresh.
    log_path.unlink()
    conn = meta.open_cache(records_root, state_root)
    try:
        meta.check_freshness(conn, records_root, project_context=ctx)
        assert (
            conn.execute("SELECT COUNT(*) FROM turns WHERE id6 = ?", (id6,)).fetchone()[
                0
            ]
            == 0
        )
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM turn_items WHERE id6 = ?", (id6,)
            ).fetchone()[0]
            == 0
        )
    finally:
        conn.close()


def test_cross_log_turn_identity_collision_records_defect_and_preserves_valid_artifact(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    ctx = _make_ctx(repo)
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"

    id_a = "11bab-bob11"
    id_b = "22cac-coc22"

    # Artifact A has two valid turns: T1 (execute #1) and T2 (verify #1).
    _write_log(
        records_root,
        id_a,
        [
            _create_event(id_a),
            _turn_envelope(
                _turn_payload(
                    run_id="run-collide-01",
                    item_position=1,
                    attempt=1,
                    turn_role="execute",
                    turn_index=1,
                ),
                seq=2,
                append=2,
            ),
            _turn_envelope(
                _turn_payload(
                    run_id="run-collide-01",
                    item_position=1,
                    attempt=1,
                    turn_role="verify",
                    turn_index=1,
                ),
                seq=3,
                append=3,
            ),
        ],
    )

    # 1. Load Artifact A first so it is the established valid artifact in index.db.
    conn = meta.open_cache(records_root, state_root)
    try:
        meta.check_freshness(conn, records_root, project_context=ctx)
        assert conn.execute(
            "SELECT valid, defect FROM artifacts WHERE id6 = ?", (id_a,)
        ).fetchone() == (1, None)

        # 2. Now add Artifact B with a non-colliding turn T3 followed by T4 colliding with A's T1.
        _write_log(
            records_root,
            id_b,
            [
                _create_event(id_b),
                _turn_envelope(
                    _turn_payload(
                        run_id="run-other-99",
                        item_position=2,
                        attempt=1,
                        turn_role="execute",
                        turn_index=1,
                    ),
                    seq=2,
                    append=2,
                ),
                _turn_envelope(
                    _turn_payload(
                        run_id="run-collide-01",
                        item_position=1,
                        attempt=1,
                        turn_role="execute",
                        turn_index=1,
                    ),
                    seq=3,
                    append=3,
                ),
            ],
        )

        # Cache refresh must NOT crash with sqlite3.IntegrityError.
        meta.check_freshness(conn, records_root, project_context=ctx)

        row_a = conn.execute(
            "SELECT valid, defect FROM artifacts WHERE id6 = ?", (id_a,)
        ).fetchone()
        assert row_a == (1, None)

        row_b = conn.execute(
            "SELECT valid, defect FROM artifacts WHERE id6 = ?", (id_b,)
        ).fetchone()
        assert row_b is not None
        assert row_b[0] == 0
        defect = row_b[1] or ""
        assert "turn-identity-collision" in defect
        assert id_a in defect
        assert id_b in defect
        assert "run-collide-01" in defect

        # File row records matching load_error.
        f_b = conn.execute(
            "SELECT load_error FROM files WHERE path = ?",
            (f"meta/{id_b}.jsonl",),
        ).fetchone()
        assert f_b is not None and "turn-identity-collision" in (f_b[0] or "")

        # Artifact A keeps both valid turns and their items intact.
        a_turns = conn.execute(
            "SELECT seq, turn_role FROM turns WHERE id6 = ? ORDER BY seq", (id_a,)
        ).fetchall()
        assert a_turns == [(2, "execute"), (3, "verify")]
        a_items = conn.execute(
            "SELECT COUNT(*) FROM turn_items WHERE id6 = ?", (id_a,)
        ).fetchone()[0]
        assert a_items == 4

        # Artifact B's savepoint rolled back completely: zero partial turns or turn_items rows
        # (including its earlier non-colliding turn T3 at seq 2).
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM turns WHERE id6 = ?", (id_b,)
            ).fetchone()[0]
            == 0
        )
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM turn_items WHERE id6 = ?", (id_b,)
            ).fetchone()[0]
            == 0
        )
    finally:
        conn.close()

    # 3. Cold rebuild with both logs already on disk must also complete cleanly, leaving
    # exactly one valid artifact with all its turns and one invalid artifact with zero partial rows.
    (state_root / "index.db").unlink()
    conn2 = meta.open_cache(records_root, state_root)
    try:
        meta.check_freshness(conn2, records_root, project_context=ctx)
        rows = {
            r[0]: (r[1], r[2])
            for r in conn2.execute(
                "SELECT id6, valid, defect FROM artifacts WHERE id6 IN (?, ?)",
                (id_a, id_b),
            ).fetchall()
        }
        valid_ids = [k for k, (v, _) in rows.items() if v == 1]
        invalid_ids = [k for k, (v, _) in rows.items() if v == 0]
        assert len(valid_ids) == 1
        assert len(invalid_ids) == 1
        bad_id = invalid_ids[0]
        good_id = valid_ids[0]
        bad_defect = rows[bad_id][1] or ""
        assert "turn-identity-collision" in bad_defect
        assert id_a in bad_defect and id_b in bad_defect
        assert (
            conn2.execute(
                "SELECT COUNT(*) FROM turns WHERE id6 = ?", (good_id,)
            ).fetchone()[0]
            == 2
        )
        assert (
            conn2.execute(
                "SELECT COUNT(*) FROM turns WHERE id6 = ?", (bad_id,)
            ).fetchone()[0]
            == 0
        )
        assert (
            conn2.execute(
                "SELECT COUNT(*) FROM turn_items WHERE id6 = ?", (bad_id,)
            ).fetchone()[0]
            == 0
        )
    finally:
        conn2.close()


def test_query_turns_and_query_turn_items_filters_and_ephemeral_clone_safety(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    ctx = _make_ctx(repo)
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"

    id_a = "11bab-bob11"
    id_b = "22cac-coc22"

    _write_log(
        records_root,
        id_a,
        [
            _create_event(id_a),
            _turn_envelope(
                _turn_payload(
                    run_id="run-q-01",
                    item_position=1,
                    attempt=1,
                    turn_role="execute",
                    turn_index=1,
                    host="oc",
                    model="anthropic/claude-sonnet-4",
                    step_count=3,
                    tokens={"input": 300, "output": 90, "total": 390},
                    cost={"amount": "0.03", "currency": "USD"},
                    cost_source="host-recorded",
                    wall_seconds=30.0,
                    include_defaults=False,
                    items=[
                        {
                            "item_id": "E-01",
                            "step_count": 2,
                            "tokens": {"input": 200, "output": 60, "total": 260},
                            "cost": {"amount": "0.02", "currency": "USD"},
                            "wall_seconds": 20.0,
                        },
                        {
                            "item_id": "V-01",
                            "step_count": 1,
                            "tokens": {"input": 100, "output": 30, "total": 130},
                            "cost": {"amount": "0.01", "currency": "USD"},
                            "wall_seconds": 10.0,
                        },
                    ],
                ),
                seq=2,
                append=2,
            ),
            _turn_envelope(
                _turn_payload(
                    run_id="run-q-01",
                    item_position=1,
                    attempt=1,
                    turn_role="verify",
                    turn_index=1,
                    host="agy",
                    model="google/gemini-pro",
                    step_count=2,
                    tokens={"input": 200, "output": 50, "total": 250},
                    cost={"amount": "0.01", "currency": "USD"},
                    cost_source="priced",
                    price_rate_set="gemini-2026",
                    wall_seconds=15.0,
                    include_defaults=False,
                    items=[
                        {
                            "item_id": "V-01",
                            "step_count": 2,
                            "tokens": {"input": 200, "output": 50, "total": 250},
                            "cost": {"amount": "0.01", "currency": "USD"},
                            "wall_seconds": 15.0,
                        }
                    ],
                ),
                seq=3,
                append=3,
            ),
        ],
    )
    _write_log(
        records_root,
        id_b,
        [
            _create_event(id_b, artifact_type="spec", status="to-review"),
            _turn_envelope(
                _turn_payload(
                    run_id="run-q-02",
                    item_position=1,
                    attempt=1,
                    turn_role="review",
                    turn_index=1,
                    host="codex",
                    model="openai/gpt-5",
                    step_count=1,
                    tokens={"input": 50, "output": 20, "total": 70},
                    cost=None,
                    cost_source=None,
                    wall_seconds=5.0,
                    include_defaults=False,
                    items=[
                        {
                            "item_id": "unattributed",
                            "step_count": 1,
                            "tokens": {"input": 50, "output": 20, "total": 70},
                            "wall_seconds": 5.0,
                        }
                    ],
                ),
                seq=2,
                append=2,
            ),
        ],
    )

    # Clone-safe ephemeral_if_uninitialized() must answer without creating index.db on disk.
    db_path = state_root / "index.db"
    assert not db_path.exists()
    with meta.ephemeral_if_uninitialized():
        all_turns = meta.query_turns(project_context=ctx)
        assert [(r["id6"], r["seq"]) for r in all_turns] == [
            (id_a, 2),
            (id_a, 3),
            (id_b, 2),
        ]
        verify_v_items = meta.query_turn_items(
            item_prefix="V-", turn_role="verify", project_context=ctx
        )
        assert len(verify_v_items) == 1
        assert verify_v_items[0]["id6"] == id_a
        assert verify_v_items[0]["turn_seq"] == 3
        assert verify_v_items[0]["item_id"] == "V-01"
        assert verify_v_items[0]["cost_amount"] == "0.01"
    assert not db_path.exists()

    # Standard persistent query filters.
    assert [
        r["seq"]
        for r in meta.query_turns(
            id6=id_a,
            run_id="run-q-01",
            host="agy",
            model="google/gemini-pro",
            project_context=ctx,
        )
    ] == [3]
    assert [
        (r["id6"], r["turn_seq"], r["item_id"])
        for r in meta.query_turn_items(item_prefix="V-", project_context=ctx)
    ] == [(id_a, 2, "V-01"), (id_a, 3, "V-01")]
    assert [
        (r["id6"], r["turn_seq"], r["item_id"])
        for r in meta.query_turn_items(item_id="E-01", project_context=ctx)
    ] == [(id_a, 2, "E-01")]
    assert [
        (r["id6"], r["turn_seq"], r["item_id"])
        for r in meta.query_turn_items(
            id6=id_b, turn_role="review", project_context=ctx
        )
    ] == [(id_b, 2, "unattributed")]

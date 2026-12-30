#!/usr/bin/env python3
"""CLI handlers for ``aw runs import-turns`` and clone-safe ``aw runs turns``.

Implements specification ``11dih-koc76`` (goals G1 and G2; requirements R-02, R-03, R-04,
and R-07):

- :func:`run_import_turns`: standalone crash-import CLI wrapping
  :func:`agent_workflows.turn_recording.import_turns_for_run` with run directory resolution via
  :func:`agent_workflows.runs_watch.resolve_run_dir`, fail-closed refusal on live runs or
  missing/ambiguous/corrupt run directories (exit 1), exit 2 on omitted ``<run-id>``, and
  human, ``--json``, and ``--agent`` (``aw.agent/v1``) output modes.
- :func:`run_turns_query`: clone-safe query CLI reading tracked ``turns`` and ``turn_items``
  from ``.aw/records/meta/*.jsonl`` via :func:`agent_workflows.artifact_meta.query_turns` and
  :func:`agent_workflows.artifact_meta.query_turn_items` inside
  :func:`agent_workflows.artifact_meta.ephemeral_if_uninitialized` and
  :func:`agent_workflows.artifact_meta.scan_once`. Computes exact ``NULL``-skipping totals and
  medians for tokens, ``wall_seconds``, and exact ``Decimal`` costs, labels every per-item
  figure ``self-reported``, supports strictly offline ``.aw/config/`` currency conversion
  labelling converted figures ``converted`` with rate, source, and date, and refuses missing
  exchange rates or mixed-currency totals and medians without ``--currency``.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from decimal import Decimal
import json
import re
import sys
from typing import Any, TextIO

from agent_workflows import (
    agent_schema,
    artifact_meta,
    meta_cli,
    runs_watch,
    turn_recording,
    turn_telemetry,
)
from agent_workflows.project_context import resolve_verb_repo_root
from agent_workflows.result_types import ConflictingFlagsError, select_output

__all__ = [
    "ITEM_KINDS",
    "run_import_turns",
    "run_turns_query",
]

ITEM_KINDS: tuple[str, ...] = ("all", "E", "V", "unattributed")

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[a-zA-Z]|\033\[[0-9;]*[a-zA-Z]")


def _sanitize_agent_value(val: Any) -> Any:
    cleaned = agent_schema.redact_home_paths(val)
    if isinstance(cleaned, str):
        return _ANSI_RE.sub("", cleaned)
    if isinstance(cleaned, list):
        return [_sanitize_agent_value(v) for v in cleaned]
    if isinstance(cleaned, dict):
        return {k: _sanitize_agent_value(v) for k, v in cleaned.items()}
    return cleaned


def _emit_agent_record(
    record: dict[str, Any],
    *,
    fields: Sequence[str] | None,
    stream: TextIO,
) -> None:
    sanitized = _sanitize_agent_value(record)
    filtered = agent_schema.filter_record_fields(sanitized, fields)
    stream.write(agent_schema.render_guarded_jsonl_record(filtered))
    stream.flush()


def _emit_json_payload(payload: dict[str, Any], *, stream: TextIO) -> None:
    stream.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    stream.flush()


def _emit_error(
    *,
    cmd: str,
    exit_code: int,
    message: str,
    next_cmd: str | None,
    ctx: Any,
    extra: Mapping[str, Any] | None = None,
) -> int:
    clean_msg = _sanitize_agent_value(message)
    if ctx.is_agent:
        if exit_code == 2:
            rec: dict[str, Any] = {
                "schema": agent_schema.SCHEMA_VERSION,
                "kind": "error",
                "cmd": cmd,
                "exit": 2,
                "outcome": "cannot-run",
                "verified": False,
                "complete": False,
                "error": clean_msg,
                "next": next_cmd,
            }
        else:
            rec = {
                "schema": agent_schema.SCHEMA_VERSION,
                "kind": "result",
                "cmd": cmd,
                "exit": 1,
                "outcome": "fail",
                "verified": False,
                "complete": False,
                "error": clean_msg,
                "next": next_cmd,
            }
        if extra:
            for k, v in extra.items():
                if k not in rec:
                    rec[k] = v
        _emit_agent_record(rec, fields=ctx.fields, stream=ctx.stdout)
        return exit_code

    if ctx.is_json:
        payload: dict[str, Any] = {
            "cmd": cmd,
            "ok": False,
            "exit": exit_code,
            "error": clean_msg,
            "next": next_cmd,
        }
        if extra:
            for k, v in extra.items():
                if k not in payload:
                    payload[k] = v
        _emit_json_payload(payload, stream=ctx.stdout)
        return exit_code

    ctx.stderr.write(f"aw {cmd}: {message}\n")
    if next_cmd:
        ctx.stderr.write(f"next: {next_cmd}\n")
    ctx.stderr.flush()
    return exit_code


# --- aw runs import-turns ----------------------------------------------------------------------


def _render_import_turns_human(report: turn_recording.TurnImportReport) -> str:
    lines: list[str] = []
    if report.skipped_reason == "adhoc-prompt":
        lines.append(
            f"Run {report.run_id}: skipped (untracked adhoc-prompt run; "
            f"skipped_adhoc={report.skipped_adhoc})"
        )
        return "\n".join(lines)

    mode = "dry-run preview" if report.dry_run else "import complete"
    summary_parts = [
        f"imported={report.imported}",
        f"skipped_existing={report.skipped_existing}",
    ]
    if report.skipped_adhoc:
        summary_parts.append(f"skipped_adhoc={report.skipped_adhoc}")
    if report.skipped_missing_log:
        summary_parts.append(f"skipped_missing_log={report.skipped_missing_log}")
    lines.append(f"Run {report.run_id} ({mode}): " + ", ".join(summary_parts))

    for t in report.targets:
        parts = [
            f"id6={t.get('id6', '-')}",
            f"target={t.get('target', '-')}",
            f"attempt={t.get('attempt', '-')}",
            f"role={t.get('turn_role', '-')}",
            f"turn_index={t.get('turn_index', '-')}",
            f"outcome={t.get('outcome', '-')}",
        ]
        if t.get("branch"):
            parts.append(f"branch={t['branch']}")
        if t.get("commit"):
            parts.append(f"commit={t['commit']}")
        lines.append("  - " + " ".join(parts))

    return "\n".join(lines)


def run_import_turns(
    args: argparse.Namespace,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Entry point for ``aw runs import-turns <run-id>``."""
    out_stream = stdout if stdout is not None else sys.stdout
    err_stream = stderr if stderr is not None else sys.stderr

    try:
        ctx = select_output(args, stdout=out_stream, stderr=err_stream)
    except ConflictingFlagsError as exc:
        err_stream.write(f"aw runs import-turns: {exc}\n")
        return 2

    raw_run_id = getattr(args, "run_id", None)
    run_id_str = raw_run_id.strip() if isinstance(raw_run_id, str) else ""
    if not run_id_str:
        return _emit_error(
            cmd="runs import-turns",
            exit_code=2,
            message="missing required <run-id> argument",
            next_cmd="aw runs import-turns <run-id>",
            ctx=ctx,
        )

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    dry_run = bool(getattr(args, "dry_run", False))

    run_dir, err = runs_watch.resolve_run_dir(repo_root, run_id_str, latest=False)
    if run_dir is None:
        return _emit_error(
            cmd="runs import-turns",
            exit_code=1,
            message=err or f"run not found: {run_id_str!r}",
            next_cmd="aw runs",
            ctx=ctx,
            extra={"run_id": run_id_str},
        )

    try:
        report = turn_recording.import_turns_for_run(
            repo_root,
            run_dir,
            dry_run=dry_run,
        )
    except turn_recording.LiveRunImportRefusedError as exc:
        return _emit_error(
            cmd="runs import-turns",
            exit_code=1,
            message=str(exc),
            next_cmd=f"aw runs status {run_dir.name}",
            ctx=ctx,
            extra={"run_id": run_dir.name, "refused_live": True},
        )
    except (
        FileNotFoundError,
        ValueError,
        json.JSONDecodeError,
        turn_recording.IntegrationLockUnavailableError,
        RuntimeError,
        OSError,
    ) as exc:
        return _emit_error(
            cmd="runs import-turns",
            exit_code=1,
            message=f"cannot import turns for {run_dir.name}: {exc}",
            next_cmd="aw runs",
            ctx=ctx,
            extra={"run_id": run_dir.name},
        )

    report_dict = report.to_dict()
    if report.dry_run:
        outcome = "preview"
        applied = False
        complete = False
        next_cmd: str | None = f"aw runs import-turns {report.run_id}"
    elif report.skipped_reason == "adhoc-prompt":
        outcome = "skipped"
        applied = False
        complete = True
        next_cmd = None
    else:
        outcome = "ok"
        applied = True
        complete = True
        next_cmd = None

    if ctx.is_agent:
        rec: dict[str, Any] = {
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": "runs import-turns",
            "exit": 0,
            "outcome": outcome,
            "applied": applied,
            "verified": True,
            "complete": complete,
            "next": next_cmd,
            **report_dict,
        }
        _emit_agent_record(rec, fields=ctx.fields, stream=ctx.stdout)
        return 0

    if ctx.is_json:
        payload: dict[str, Any] = {
            "cmd": "runs import-turns",
            "ok": True,
            "exit": 0,
            "outcome": outcome,
            "applied": applied,
            **report_dict,
        }
        _emit_json_payload(payload, stream=ctx.stdout)
        return 0

    ctx.stdout.write(_render_import_turns_human(report) + "\n")
    ctx.stdout.flush()
    return 0


# --- aw runs turns (clone-safe query surface) --------------------------------------------------


def _aggregate_int_series(values: Sequence[int | None]) -> dict[str, Any]:
    non_null = [int(v) for v in values if v is not None]
    if not non_null:
        return {"total": None, "median": None, "samples": 0}
    non_null.sort()
    n = len(non_null)
    mid = n // 2
    if n % 2 == 1:
        median_val: int | float = non_null[mid]
    else:
        pair_sum = non_null[mid - 1] + non_null[mid]
        median_val = pair_sum // 2 if pair_sum % 2 == 0 else pair_sum / 2.0
    return {
        "total": sum(non_null),
        "median": median_val,
        "samples": n,
    }


def _aggregate_wall_seconds(values: Sequence[float | int | None]) -> dict[str, Any]:
    non_null = [Decimal(repr(float(v))) for v in values if v is not None]
    if not non_null:
        return {"total": None, "median": None, "samples": 0}
    non_null.sort()
    n = len(non_null)
    mid = n // 2
    if n % 2 == 1:
        median_dec = non_null[mid]
    else:
        median_dec = (non_null[mid - 1] + non_null[mid]) / Decimal(2)
    total_dec = sum(non_null, Decimal(0))
    return {
        "total": float(total_dec),
        "median": float(median_dec),
        "samples": n,
    }


def _aggregate_costs(
    rows: Sequence[Mapping[str, Any]],
    *,
    target_currency: str | None,
    rates: Mapping[str, turn_telemetry.ExchangeRate] | None,
) -> dict[str, Any]:
    """Compute exact ``Decimal`` cost total and median across non-NULL rows.

    Refuses missing exchange rates and refuses BOTH mixed-currency totals AND mixed-currency
    medians when ``target_currency is None`` by raising
    :class:`turn_telemetry.CurrencyConversionError`.
    """
    entries: list[dict[str, Any]] = []
    for row in rows:
        amt = row.get("cost_amount")
        cur = row.get("cost_currency")
        if amt is None or cur is None:
            continue
        entries.append({"amount": amt, "currency": cur})

    if not entries:
        return {"total": None, "median": None, "samples": 0}

    n = len(entries)
    if target_currency is None:
        normalized: list[dict[str, str]] = []
        currencies: set[str] = set()
        for entry in entries:
            try:
                norm = turn_telemetry.normalize_money_amount(
                    entry["amount"],
                    entry["currency"] if isinstance(entry["currency"], str) else "",
                )
            except ValueError as exc:
                raise turn_telemetry.CurrencyConversionError(str(exc)) from exc
            normalized.append(norm)
            currencies.add(norm["currency"])

        if len(currencies) > 1:
            listed = ", ".join(sorted(currencies))
            raise turn_telemetry.CurrencyConversionError(
                f"cannot compute mixed-currency cost totals or medians ({listed}) "
                f"without --currency <ISO4217> (configure "
                f"'{turn_telemetry.CURRENCY_RATES_CONFIG_KEY}' in .aw/config/project.json)"
            )

        only_cur = next(iter(currencies))
        dec_values = sorted(Decimal(item["amount"]) for item in normalized)
        total_dec = sum(dec_values, Decimal(0))
        mid = n // 2
        if n % 2 == 1:
            median_dec = dec_values[mid]
        else:
            median_dec = (dec_values[mid - 1] + dec_values[mid]) / Decimal(2)

        total_str = turn_telemetry.format_canonical_decimal(total_dec)
        median_str = turn_telemetry.format_canonical_decimal(median_dec)
        assert total_str is not None and median_str is not None
        return {
            "total": {
                "amount": total_str,
                "currency": only_cur,
                "converted": False,
            },
            "median": {
                "amount": median_str,
                "currency": only_cur,
                "converted": False,
            },
            "samples": n,
        }

    # Explicit target_currency: convert each non-NULL entry offline using exact Decimal math.
    converted_decimals: list[Decimal] = []
    any_converted = False
    applied_rates: list[dict[str, str]] = []
    seen_rate_keys: set[tuple[str, str, str, str]] = set()

    for entry in entries:
        src_cur = entry["currency"] if isinstance(entry["currency"], str) else ""
        conv = turn_telemetry.convert_money_amount(entry, target_currency, rates)
        converted_decimals.append(Decimal(conv["amount"]))
        if conv["converted"]:
            any_converted = True
            pair = f"{src_cur}->{target_currency}"
            rkey = (pair, conv["rate"], conv["source"], conv["date"])
            if rkey not in seen_rate_keys:
                seen_rate_keys.add(rkey)
                applied_rates.append(
                    {
                        "pair": pair,
                        "rate": conv["rate"],
                        "source": conv["source"],
                        "date": conv["date"],
                    }
                )

    converted_decimals.sort()
    total_dec = sum(converted_decimals, Decimal(0))
    mid = n // 2
    if n % 2 == 1:
        median_dec = converted_decimals[mid]
    else:
        median_dec = (converted_decimals[mid - 1] + converted_decimals[mid]) / Decimal(
            2
        )

    total_str = turn_telemetry.format_canonical_decimal(total_dec)
    median_str = turn_telemetry.format_canonical_decimal(median_dec)
    assert total_str is not None and median_str is not None

    def _money_result(amount_str: str) -> dict[str, Any]:
        out: dict[str, Any] = {
            "amount": amount_str,
            "currency": target_currency,
            "converted": any_converted,
        }
        if any_converted:
            if len(applied_rates) == 1:
                out["rate"] = applied_rates[0]["rate"]
                out["source"] = applied_rates[0]["source"]
                out["date"] = applied_rates[0]["date"]
            out["rates_applied"] = list(applied_rates)
        return out

    return {
        "total": _money_result(total_str),
        "median": _money_result(median_str),
        "samples": n,
    }


def _annotate_row_cost(
    row: Mapping[str, Any],
    *,
    target_currency: str | None,
    rates: Mapping[str, turn_telemetry.ExchangeRate] | None,
) -> dict[str, Any] | None:
    amt = row.get("cost_amount")
    cur = row.get("cost_currency")
    if amt is None or cur is None:
        return None
    if target_currency is None:
        norm = turn_telemetry.normalize_money_amount(
            amt, cur if isinstance(cur, str) else ""
        )
        return {
            "amount": norm["amount"],
            "currency": norm["currency"],
            "converted": False,
        }
    return turn_telemetry.convert_money_amount(
        {"amount": amt, "currency": cur},
        target_currency,
        rates,
    )


def _summarize_rows(
    rows: Sequence[Mapping[str, Any]],
    *,
    target_currency: str | None,
    rates: Mapping[str, turn_telemetry.ExchangeRate] | None,
    attribution: str | None = None,
) -> dict[str, Any]:
    tokens_summary = {
        key: _aggregate_int_series([r.get(f"tokens_{key}") for r in rows])
        for key in turn_telemetry.TOKEN_KEYS
    }
    wall_summary = _aggregate_wall_seconds([r.get("wall_seconds") for r in rows])
    cost_summary = _aggregate_costs(
        rows,
        target_currency=target_currency,
        rates=rates,
    )
    summary: dict[str, Any] = {
        "count": len(rows),
        "tokens": tokens_summary,
        "wall_seconds": wall_summary,
        "cost": cost_summary,
    }
    if attribution is not None:
        summary["attribution"] = attribution
    return summary


def _fmt_num(val: int | float | None) -> str:
    if val is None:
        return "-"
    if isinstance(val, int):
        return str(val)
    if float(val).is_integer():
        return str(int(val))
    return f"{val:.6f}".rstrip("0").rstrip(".")


def _fmt_cost_obj(cost_obj: Mapping[str, Any] | None) -> str:
    if cost_obj is None:
        return "-"
    base = f"{cost_obj['amount']} {cost_obj['currency']}"
    if cost_obj.get("converted"):
        if "rate" in cost_obj and "source" in cost_obj and "date" in cost_obj:
            return (
                f"{base} [converted: rate={cost_obj['rate']} "
                f"source={cost_obj['source']} date={cost_obj['date']}]"
            )
        rates_applied = cost_obj.get("rates_applied") or []
        if rates_applied:
            parts = [
                f"{r['pair']}={r['rate']} ({r['source']} {r['date']})"
                for r in rates_applied
            ]
            return f"{base} [converted: {'; '.join(parts)}]"
        return f"{base} [converted]"
    return base


def _render_turns_query_human(
    *,
    filters: Mapping[str, Any],
    turn_summary: Mapping[str, Any],
    item_summary: Mapping[str, Any],
    turns_out: Sequence[Mapping[str, Any]],
    items_out: Sequence[Mapping[str, Any]],
) -> str:
    lines: list[str] = []
    filter_parts: list[str] = []
    if filters.get("id6"):
        filter_parts.append(f"id6={filters['id6']}")
    if filters.get("role"):
        filter_parts.append(f"role={filters['role']}")
    filter_parts.append(f"item_kind={filters.get('item_kind', 'all')}")
    if filters.get("currency"):
        filter_parts.append(f"currency={filters['currency']}")
    lines.append("Tracked turns query (" + ", ".join(filter_parts) + "):")

    # Turns summary
    t_count = turn_summary["count"]
    t_tok = turn_summary["tokens"]
    t_wall = turn_summary["wall_seconds"]
    t_cost = turn_summary["cost"]
    lines.append(f"Turns ({t_count} row(s)) [source: tracked]:")
    lines.append(
        f"  tokens total: median={_fmt_num(t_tok['total']['median'])} "
        f"total={_fmt_num(t_tok['total']['total'])} "
        f"(n={t_tok['total']['samples']})"
    )
    comp_parts = []
    for key in ("input", "output", "cache_read", "cache_write", "reasoning"):
        c = t_tok[key]
        if c["samples"] > 0:
            comp_parts.append(
                f"{key}: median={_fmt_num(c['median'])} total={_fmt_num(c['total'])} (n={c['samples']})"
            )
    if comp_parts:
        lines.append("  token components: " + ", ".join(comp_parts))
    lines.append(
        f"  wall_seconds: median={_fmt_num(t_wall['median'])} "
        f"total={_fmt_num(t_wall['total'])} (n={t_wall['samples']})"
    )
    lines.append(
        f"  cost: median={_fmt_cost_obj(t_cost['median'])} "
        f"total={_fmt_cost_obj(t_cost['total'])} (n={t_cost['samples']})"
    )

    # Per-item summary (always labelled self-reported)
    i_count = item_summary["count"]
    i_tok = item_summary["tokens"]
    i_wall = item_summary["wall_seconds"]
    i_cost = item_summary["cost"]
    lines.append(f"Turn items ({i_count} row(s)) [source: tracked] [self-reported]:")
    lines.append(
        f"  tokens total: median={_fmt_num(i_tok['total']['median'])} "
        f"total={_fmt_num(i_tok['total']['total'])} "
        f"(n={i_tok['total']['samples']}) [self-reported]"
    )
    i_comp_parts = []
    for key in ("input", "output", "cache_read", "cache_write", "reasoning"):
        c = i_tok[key]
        if c["samples"] > 0:
            i_comp_parts.append(
                f"{key}: median={_fmt_num(c['median'])} total={_fmt_num(c['total'])} (n={c['samples']})"
            )
    if i_comp_parts:
        lines.append(
            "  token components: " + ", ".join(i_comp_parts) + " [self-reported]"
        )
    lines.append(
        f"  wall_seconds: median={_fmt_num(i_wall['median'])} "
        f"total={_fmt_num(i_wall['total'])} (n={i_wall['samples']}) [self-reported]"
    )
    lines.append(
        f"  cost: median={_fmt_cost_obj(i_cost['median'])} "
        f"total={_fmt_cost_obj(i_cost['total'])} (n={i_cost['samples']}) [self-reported]"
    )

    if items_out:
        lines.append("Item rows [self-reported]:")
        for row in items_out:
            parts = [
                f"{row.get('id6', '-')}",
                f"turn_seq={row.get('turn_seq', '-')}",
                f"item={row.get('item_id', '-')}",
                f"steps={_fmt_num(row.get('step_count'))}",
                f"tokens={_fmt_num(row.get('tokens_total'))}",
                f"cost={_fmt_cost_obj(row.get('display_cost'))}",
                f"wall_seconds={_fmt_num(row.get('wall_seconds'))}",
                "[self-reported]",
            ]
            lines.append("  - " + " ".join(parts))

    if turns_out and not items_out:
        lines.append("Turn rows [source: tracked]:")
        for row in turns_out:
            parts = [
                f"{row.get('id6', '-')}",
                f"seq={row.get('seq', '-')}",
                f"role={row.get('turn_role', '-')}",
                f"turn_index={row.get('turn_index', '-')}",
                f"outcome={row.get('outcome', '-')}",
                f"tokens={_fmt_num(row.get('tokens_total'))}",
                f"cost={_fmt_cost_obj(row.get('display_cost'))}",
                f"wall_seconds={_fmt_num(row.get('wall_seconds'))}",
            ]
            lines.append("  - " + " ".join(parts))

    return "\n".join(lines)


def run_turns_query(
    args: argparse.Namespace,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Entry point for clone-safe ``aw runs turns``."""
    out_stream = stdout if stdout is not None else sys.stdout
    err_stream = stderr if stderr is not None else sys.stderr

    try:
        ctx = select_output(args, stdout=out_stream, stderr=err_stream)
    except ConflictingFlagsError as exc:
        err_stream.write(f"aw runs turns: {exc}\n")
        return 2

    raw_id6 = getattr(args, "ipd", None)
    id6_filter = (
        raw_id6.strip() if isinstance(raw_id6, str) and raw_id6.strip() else None
    )

    raw_role = getattr(args, "role", None)
    role_filter = (
        raw_role.strip() if isinstance(raw_role, str) and raw_role.strip() else None
    )
    if role_filter is not None and role_filter not in turn_telemetry.TURN_ROLES:
        valid_roles = ", ".join(turn_telemetry.TURN_ROLES)
        return _emit_error(
            cmd="runs turns",
            exit_code=2,
            message=f"unknown --role {role_filter!r}; valid roles: {valid_roles}",
            next_cmd="aw runs turns --help",
            ctx=ctx,
        )

    raw_item_kind = getattr(args, "item_kind", None)
    item_kind = (
        raw_item_kind.strip()
        if isinstance(raw_item_kind, str) and raw_item_kind.strip()
        else "all"
    )
    if item_kind not in ITEM_KINDS:
        valid_kinds = ", ".join(ITEM_KINDS)
        return _emit_error(
            cmd="runs turns",
            exit_code=2,
            message=f"invalid --item-kind {item_kind!r}; expected one of: {valid_kinds}",
            next_cmd="aw runs turns --help",
            ctx=ctx,
        )

    raw_currency = getattr(args, "currency", None)
    target_currency: str | None = None
    if raw_currency is not None:
        if (
            not isinstance(raw_currency, str)
            or turn_telemetry.ISO_4217_RE.match(raw_currency) is None
        ):
            return _emit_error(
                cmd="runs turns",
                exit_code=2,
                message=(
                    f"invalid --currency {raw_currency!r}; expected a 3-letter uppercase "
                    f"ISO 4217 code (for example USD or EUR)"
                ),
                next_cmd="aw runs turns --help",
                ctx=ctx,
            )
        target_currency = raw_currency

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))

    rates: dict[str, turn_telemetry.ExchangeRate] | None = None
    if target_currency is not None:
        try:
            rates = turn_telemetry.load_currency_exchange_rates(repo_root)
        except turn_telemetry.CurrencyConversionError as exc:
            return _emit_error(
                cmd="runs turns",
                exit_code=1,
                message=str(exc),
                next_cmd="aw runs turns --help",
                ctx=ctx,
            )

    item_id_kw: str | None = None
    item_prefix_kw: str | None = None
    if item_kind == "E":
        item_prefix_kw = "E-"
    elif item_kind == "V":
        item_prefix_kw = "V-"
    elif item_kind == "unattributed":
        item_id_kw = "unattributed"

    meta_ctx = meta_cli.meta_context(repo_root)
    with artifact_meta.ephemeral_if_uninitialized(), artifact_meta.scan_once():
        turn_rows = artifact_meta.query_turns(
            id6=id6_filter,
            turn_role=role_filter,
            project_context=meta_ctx,
        )
        item_rows = artifact_meta.query_turn_items(
            id6=id6_filter,
            item_id=item_id_kw,
            item_prefix=item_prefix_kw,
            turn_role=role_filter,
            project_context=meta_ctx,
        )

    try:
        turn_summary = _summarize_rows(
            turn_rows,
            target_currency=target_currency,
            rates=rates,
        )
        item_summary = _summarize_rows(
            item_rows,
            target_currency=target_currency,
            rates=rates,
            attribution="self-reported",
        )
        turns_out: list[dict[str, Any]] = []
        for row in turn_rows:
            r_copy = dict(row)
            r_copy["source"] = "tracked"
            r_copy["display_cost"] = _annotate_row_cost(
                row, target_currency=target_currency, rates=rates
            )
            turns_out.append(r_copy)
        items_out: list[dict[str, Any]] = []
        for row in item_rows:
            r_copy = dict(row)
            r_copy["source"] = "tracked"
            r_copy["attribution"] = "self-reported"
            r_copy["display_cost"] = _annotate_row_cost(
                row, target_currency=target_currency, rates=rates
            )
            items_out.append(r_copy)
    except turn_telemetry.CurrencyConversionError as exc:
        return _emit_error(
            cmd="runs turns",
            exit_code=1,
            message=str(exc),
            next_cmd=(
                f"aw runs turns --currency {target_currency}"
                if target_currency
                else "aw runs turns --currency USD"
            ),
            ctx=ctx,
        )

    filters: dict[str, Any] = {
        "id6": id6_filter,
        "role": role_filter,
        "item_kind": item_kind,
        "currency": target_currency,
    }

    if ctx.is_agent:
        rec: dict[str, Any] = {
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": "runs turns",
            "exit": 0,
            "outcome": "ok",
            "verified": True,
            "complete": True,
            "next": None,
            "filters": filters,
            "turn_summary": turn_summary,
            "item_summary": item_summary,
            "turns": turns_out,
            "turn_items": items_out,
        }
        _emit_agent_record(rec, fields=ctx.fields, stream=ctx.stdout)
        return 0

    if ctx.is_json:
        payload: dict[str, Any] = {
            "cmd": "runs turns",
            "ok": True,
            "exit": 0,
            "filters": filters,
            "turn_summary": turn_summary,
            "item_summary": item_summary,
            "turns": turns_out,
            "turn_items": items_out,
        }
        _emit_json_payload(payload, stream=ctx.stdout)
        return 0

    ctx.stdout.write(
        _render_turns_query_human(
            filters=filters,
            turn_summary=turn_summary,
            item_summary=item_summary,
            turns_out=turns_out,
            items_out=items_out,
        )
        + "\n"
    )
    ctx.stdout.flush()
    return 0

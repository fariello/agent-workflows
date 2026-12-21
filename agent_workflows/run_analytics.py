#!/usr/bin/env python3
"""Normalized run INGESTION: turn heterogeneous run artifacts into one auditable fact table.

WHERE THIS SITS. :mod:`agent_workflows.run_analytics_sources` reads artifacts and says what each
driver generation provides; :mod:`agent_workflows.run_analytics_schema` defines the fact contract,
the four-state provenance, the open token component map and the conservation check; THIS module
composes the two into per-run/per-IPD/per-attempt/per-phase facts, enforces conservation and
deduplication, summarizes quality, and hands the result to Order 02's cache.

THERE IS EXACTLY ONE PRIVACY BOUNDARY AND IT IS NOT HERE.
:func:`agent_workflows.run_analytics_privacy.project_facts` is the single allowlist every persisted
fact crosses, and :func:`agent_workflows.run_analytics_cache.build_entry` is the only constructor
that reaches an envelope. This module therefore writes NO sanitizer, NO second allowlist and NO
second projector: :func:`project_run_facts` routes every grain through the shipped projector, so a
key the allowlist does not name is REFUSED here rather than silently persisted. Two allowlists drift
and the weaker one becomes the effective boundary, which is exactly the property Order 02 exists to
prevent.

THE PRIVACY RISK IN THE SOURCE DATA IS MEASURED, NOT THEORETICAL. Every ``state.json`` in this
repository's own corpus carries an ABSOLUTE ``repo`` path, and scanning that ONE field with the
shipped detector returns ``home-path`` and ``handle``, both at ``fail`` severity. The corpus also
holds hundreds of prompt and session transcripts, roughly 238 MB of model conversation. So the first
field an ingester reads is already a forbidden value, and the defenses are specific:
:func:`build_run_facts` never copies ``repo``, ``driver.path``, ``manifest``, ``runbook``, a prompt
path or a session path into a fact; the driver generation reaches a fact as the BASENAME-derived
label (``oc_runipd``), never the path it came from; and no fact field holds a filename, only an
artifact FAMILY label.

WHAT IS PERSISTED VERSUS WHAT IS RETURNED, stated because it is a real limitation rather than an
oversight. Order 02's envelope has ONE ``metric_facts`` object plus an ``event_facts`` list whose
allowlist carries no identity keys (no ``ipd_id6``, no ``position``, no ``attempt``), so the finer
grains cannot be persisted through it today without widening a sibling Order's shipped contract that
this module does not own. :func:`build_run_facts` therefore returns the COMPLETE typed table to its
caller and :func:`build_cache_facts` persists the run grain plus per-event shape facts, with every
grain still validated by the projector. When the envelope gains a fact-table member, the finer grains
pass through unchanged and no fact shape changes.

CONSERVATION IS CHECKED, NOT ASSUMED, AND IT IS NEVER LOOSENED. See
:func:`agent_workflows.run_analytics_schema.check_conservation` for the measurement that chose the
all-components form over the four-term one. When it fires here, :func:`build_run_facts` records a
``conservation-violation`` quality flag and KEEPS the raw components: the honest response to a
violation is to surface the numbers, never to widen a tolerance until the check passes.

Stdlib only.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import math
from pathlib import Path
import sqlite3
from typing import Any, Iterable, Mapping, Sequence

from agent_workflows import run_analytics_privacy as privacy
from agent_workflows import run_analytics_schema as schema
from agent_workflows import run_analytics_sources as sources
from agent_workflows.run_analytics_schema import (
    Fact,
    Grain,
    Phase,
    Provenance,
    QualitySummary,
    Usage,
    Value,
    measured,
    missing,
    not_applicable,
    recorded,
)

__all__ = [
    "INGEST_SCHEMA_VERSION",
    "PRODUCER_METRIC_KEYS",
    "PRODUCER_EVENT_KEYS",
    "STARTUP_TIMING_METRIC_KEYS",
    "RunFacts",
    "build_run_facts",
    "build_run_facts_from_index",
    "build_cache_facts",
    "build_cache_facts_from_index",
    "project_run_facts",
    "ingest_corpus",
    "conservation_survey",
    "update_analytics_cache",
    "extract_startup_timings",
    "summarize_startup_timings",
]


#: Startup latency metric keys recorded on the RUN grain when present (omitted on legacy runs).
STARTUP_TIMING_METRIC_KEYS: tuple[str, ...] = (
    "startup_to_first_output_seconds",
    "startup_to_first_question_seconds",
    "startup_to_first_execution_seconds",
    "first_output_to_first_question_seconds",
    "first_question_to_first_execution_seconds",
    "first_output_to_first_execution_seconds",
)


#: The ingestion layer's own version, bumped when the :class:`RunFacts` SHAPE changes.
INGEST_SCHEMA_VERSION = 1

#: The producer's declared output vocabulary for run-grain metrics and event-grain facts.
#:
#: THESE CONSTANTS EXIST TO INVALIDATE CACHE ENTRIES when the producer's emitted vocabulary
#: changes, folding into :func:`agent_workflows.run_analytics_cache.source_fingerprint`.
#: They are the producer's own vocabulary and are deliberately NOT
#: :data:`agent_workflows.run_analytics_privacy.ALLOWED_METRIC_KEYS`: 49zeg-bah57 changed the producer
#: without touching the allowlist (which already permitted event_count before 49zeg-bah57 computed it),
#: and the allowlist is a loose superset (49 keys against the 19 a rich run emits).
#:
#: Both constants are defined in terms of :func:`build_cache_facts`, which is the function
#: whose output the cache envelope actually persists. A constant covering keys the envelope
#: never stores (such as the 26-key all-grain union across finer grains) could never equal what
#: tests observe, and one covering fewer would invalidate every corpus on the first run that emits
#: the missing key.
#:
#: The guard in tests/test_run_analytics.py keeps this declaration honest by asserting exact
#: equality against what build_cache_facts emits for a rich reference run.
PRODUCER_METRIC_KEYS: tuple[str, ...] = (
    "cost",
    "cost_currency",
    "cost_is_estimate",
    "driver_generation",
    "ended_at",
    "event_count",
    "first_output_to_first_execution_seconds",
    "first_output_to_first_question_seconds",
    "first_question_to_first_execution_seconds",
    "host_kind",
    "model",
    "observed_activity_seconds",
    "overlap_seconds",
    "phase",
    "quality_flags",
    "run_id",
    "started_at",
    "startup_to_first_execution_seconds",
    "startup_to_first_output_seconds",
    "startup_to_first_question_seconds",
    "status",
    "token_total",
    "tokens",
    "unattributed_seconds",
    "wall_seconds",
)

PRODUCER_EVENT_KEYS: tuple[str, ...] = (
    "event_type",
    "phase",
    "sequence",
    "timestamp",
)

#: Queue-item statuses that mean the item finished successfully. Used only to label an outcome, never
#: to decide whether a fact exists.
_TERMINAL_OK = frozenset({"executed", "reviewed", "auto-approved", "verified-split"})

#: Key under ``options`` carrying runner-resolved cost attribution records.
#: Defined locally to avoid importing runner_shared (see E-02 / F-8); mirrors
#: runner_shared.COST_ATTRIBUTION_KEY and agreement is pinned in test_run_analytics.py.
_COST_ATTRIBUTION_KEY = "cost_attribution"


@dataclass(frozen=True)
class RunFacts:
    """Every fact one run yields, plus its quality summary and conservation results.

    ``facts`` spans grains (run, ipd, attempt, phase, event) and is already DEDUPLICATED, so a
    resumed or multi-attempt run appears once per genuine observation rather than once per source
    that mentioned it.
    """

    run_id: str
    inventory: sources.RunInventory
    facts: tuple[Fact, ...]
    quality: QualitySummary
    #: One result per attempt-grain fact carrying a provider total. A violation is REPORTED, not
    #: repaired, and never silences the check.
    conservation: tuple[schema.ConservationResult, ...] = ()

    def by_grain(self, grain: Grain) -> tuple[Fact, ...]:
        return tuple(f for f in self.facts if f.grain is grain)

    @property
    def conservation_holds(self) -> bool:
        return all(r.holds for r in self.conservation)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": INGEST_SCHEMA_VERSION,
            "run_id": self.run_id,
            "inventory": self.inventory.to_dict(),
            "facts": [f.to_dict() for f in self.facts],
            "quality": self.quality.to_dict(),
            "conservation": [r.to_dict() for r in self.conservation],
        }


# --- Small readers ------------------------------------------------------------------------------
def _iso(value: Any) -> str:
    """A timestamp string, or ``""``. Shape-checked, because the projector requires ISO-8601."""

    text = str(value or "").strip()
    if not text:
        return ""
    return text if privacy._TIMESTAMP_RE.match(text) else ""


def _epoch(value: Any) -> float | None:
    """Parse an ISO timestamp to epoch seconds, or ``None``. Never raises."""

    import datetime as _dt

    text = str(value or "").strip()
    if not text:
        return None
    try:
        cleaned = text.replace("Z", "+00:00")
        parsed = _dt.datetime.fromisoformat(cleaned)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=_dt.timezone.utc)
        return parsed.timestamp()
    except (ValueError, TypeError):
        return None


def _label(value: Any, *, default: str = "") -> str:
    """A short closed-vocabulary label, or ``default``.

    Anything path-shaped or free-text is DROPPED rather than truncated, because a truncated path is
    still a path fragment and this is the function standing between a raw state field and a fact.
    """

    text = str(value or "").strip()
    if not text:
        return default
    if privacy._looks_like_path(text) or not privacy._LABEL_RE.match(text):
        return default
    return text


def _model_label(value: Any, *, default: str = "") -> str:
    """A model identifier or display-name label, or ``default``.

    Admits display names with single interior spaces and parentheses via
    :func:`run_analytics_privacy._is_model_label`, while strictly refusing filesystem paths,
    quotes and shell metacharacters.
    """

    text = str(value or "").strip()
    if not text:
        return default
    if not privacy._is_model_label(text):
        return default
    return text


def _model_of(state: Mapping[str, Any]) -> str:
    options = state.get("options")
    if not isinstance(options, Mapping):
        return ""
    model = _model_label(options.get("model"))
    if model:
        return model
    ca = options.get(_COST_ATTRIBUTION_KEY)
    if isinstance(ca, Mapping):
        return _model_label(ca.get("model"))
    return ""


def _verify_model_of(state: Mapping[str, Any], executor_model: str) -> str:
    """The model credited for the verify phase, falling back to ``executor_model``."""

    options = state.get("options")
    if isinstance(options, Mapping):
        v_ca = options.get("verify_" + _COST_ATTRIBUTION_KEY)
        if isinstance(v_ca, Mapping):
            v_ca_model = _model_label(v_ca.get("model"))
            if v_ca_model:
                return v_ca_model
        v_opt_model = _model_label(options.get("verify_model"))
        if v_opt_model:
            return v_opt_model
    return executor_model


def _phase_of(item: Mapping[str, Any]) -> Phase:
    """The phase an item's own action implies. ``review`` items are not execution measurements."""

    action = str(item.get("action") or "execute").strip().lower()
    if action == "review":
        return Phase.REVIEW
    return Phase.EXECUTE


# --- Fact construction --------------------------------------------------------------------------
def _usage_for_phase(
    raw_cost: float | None,
    raw_tokens: Mapping[str, Any] | None,
    *,
    applicable: bool,
    absent_note: str,
) -> Usage:
    """Build a :class:`Usage` for one phase, distinguishing THREE kinds of absence.

    This is where the four-state provenance earns its keep. A verify phase that never ran is
    ``not-applicable``; a phase whose driver generation could not record usage is ``unavailable``; a
    phase that should have usage and does not is ``missing``. All three are absent and NONE is zero,
    so an aggregation over them cannot quietly report a free run.
    """

    if not applicable:
        return Usage(components={}, cost=not_applicable(absent_note))
    cost_value: Value
    if raw_cost is None:
        cost_value = missing(absent_note)
    else:
        cost_value = recorded(raw_cost)
    return schema.usage_from_mapping(
        raw_tokens, provenance=Provenance.RECORDED, cost=cost_value
    )


def _attempt_intervals(
    attempts: Sequence[Mapping[str, Any]],
) -> list[tuple[float, float]]:
    """``(start, end)`` epoch pairs for every attempt that has both. Unclosed attempts are omitted.

    Omitted rather than end-stamped with "now": inventing an end time would fabricate a duration,
    and the resulting number would be indistinguishable from a measured one.
    """

    spans: list[tuple[float, float]] = []
    for attempt in attempts:
        start = _epoch(attempt.get("started_at"))
        end = _epoch(attempt.get("ended_at"))
        if start is not None and end is not None and end >= start:
            spans.append((start, end))
    return spans


#: Queue-item statuses that mean NO agent turn was ever dispatched for that item, so the item has no
#: token usage to record. Measured across this repository's own corpus (180 analyzed runs, both
#: hosts): of 32 runs with no token total, 19 dispatched no attempt, 3 were orchestrate-only, 2 were
#: refused pre-launch by the clean-base gate, 4 were still running or interrupted, 1 was
#: dependency-blocked, and 1 had no state at all. Every one of the 32 was CORRECTLY empty, and the
#: decisive check (a completed item, a non-empty session, and no tokens) returned zero runs.
_NO_DISPATCH_STATUSES: frozenset[str] = frozenset(
    {
        "queued",
        "not-attempted",
        "skipped",
        "dependency-blocked",
        "refused",
        "deferred",
        "blocked",
        "cancelled",
        "retired",
    }
)

#: Queue-item statuses that mean the item is NOT FINISHED, so its usage may still be written. An
#: absence here is neither a producer defect nor a settled nothing-to-record: it is simply not yet
#: known, and calling it either would be a claim the run cannot support.
_UNFINISHED_STATUSES: frozenset[str] = frozenset({"running", "interrupted"})

#: Queue actions that perform NO agent work by construction. An orchestrator is retired from its
#: children's state on disk and spends no agent turn, so it can have no tokens.
_NO_AGENT_ACTIONS: frozenset[str] = frozenset({"orchestrate", "retire", "review-only"})

#: The flag naming a token absence THIS LAYER CAN EXPLAIN: nothing was dispatched, so there was
#: nothing to record. Consumed by the query layer to separate that from an unexplained absence.
TOKENS_NOTHING_TO_RECORD_FLAG = "tokens-nothing-to-record"

#: The flag naming a run whose token absence is NOT YET DECIDABLE because work is still in flight.
TOKENS_RUN_UNFINISHED_FLAG = "tokens-run-unfinished"


def _token_absence_flags(
    queue_items: Sequence[Mapping[str, Any]], run_usage: Usage
) -> list[str]:
    """Flags EXPLAINING an absent run-grain token total, or ``[]`` when it is present.

    THE DISTINCTION THIS EXISTS FOR. A single "missing" count folds together two opposite facts: a
    value the producer failed to record, and a value that could not exist because no agent turn ever
    happened. An operator reads the folded number as the first and it is usually the second, which is
    the defect this function supplies the evidence to fix. It classifies ONLY absence and asserts
    nothing when the total is present, so a run with tokens is never flagged.

    Deliberately conservative in three ways, because an over-eager explanation would excuse a real
    loss. FIRST, a run with NO queue items at all is nothing-to-record: there was no work. SECOND, a
    run is nothing-to-record only when EVERY item either dispatched nothing or performs no agent work
    by construction; one genuinely executed item with no tokens leaves the absence UNEXPLAINED, which
    is exactly the case that must keep reading as a defect. THIRD, an unfinished item yields its own
    separate flag rather than the nothing-to-record one, because "not written yet" is a third state
    and collapsing it into either neighbour would assert something the run has not settled.
    """

    if run_usage.total.is_present:
        return []
    if not queue_items:
        return [TOKENS_NOTHING_TO_RECORD_FLAG]

    unfinished = False
    explained = True
    for item in queue_items:
        status = str(item.get("status") or "").strip().lower()
        action = str(item.get("action") or "execute").strip().lower()
        attempts = [a for a in (item.get("attempts") or []) if isinstance(a, Mapping)]
        if status in _UNFINISHED_STATUSES:
            unfinished = True
            continue
        if action in _NO_AGENT_ACTIONS:
            continue
        if status in _NO_DISPATCH_STATUSES and not attempts:
            continue
        if not attempts:
            # No attempt was dispatched, whatever the status label says. An item that finished
            # without ever launching an agent has nothing to record, and treating an unrecognized
            # status as unexplained here would flag every future status token as a defect.
            continue
        explained = False

    flags: list[str] = []
    if unfinished:
        flags.append(TOKENS_RUN_UNFINISHED_FLAG)
    elif explained:
        flags.append(TOKENS_NOTHING_TO_RECORD_FLAG)
    return flags


def build_run_facts(run_dir: Path | str) -> RunFacts:
    """Normalize ONE run directory into its complete fact table.

    NEVER RAISES FOR A DAMAGED RUN. An unreadable ``state.json`` yields a RunFacts with no facts, an
    ``is_complete=False`` quality summary and a ``state-unreadable`` warning; a corrupt event line is
    skipped and counted. That containment is the requirement: one damaged member of a corpus must
    degrade ITSELF and never abort the sweep or contaminate another run's numbers.
    """

    base = Path(run_dir)
    inventory = sources.inventory_run(base)
    if not inventory.readable:
        return RunFacts(
            run_id=inventory.run_id,
            inventory=inventory,
            facts=(),
            quality=QualitySummary(
                run_id=inventory.run_id,
                warnings=("state-unreadable",),
                is_complete=False,
            ),
        )

    state = sources.read_state(base).payload
    run_id = str(state.get("run_id") or base.name)
    generation = inventory.generation
    host = inventory.host
    model = _model_of(state)
    verify_model = _verify_model_of(state, model)
    warnings: list[str] = list(inventory.warnings)

    facts: list[Fact] = []
    conservation: list[schema.ConservationResult] = []
    per_item_usage: list[Usage] = []
    all_spans: list[tuple[float, float]] = []

    queue = state.get("queue")
    queue_items = [i for i in (queue or []) if isinstance(i, Mapping)]

    for item in queue_items:
        id6 = _label(item.get("id6"))
        set_id = _label(item.get("setid"))
        position = item.get("position")
        position = position if isinstance(position, int) else None
        item_phase = _phase_of(item)
        status = str(item.get("status") or "").strip().lower()
        outcome = _label(status, default="unknown")
        attempts = [a for a in (item.get("attempts") or []) if isinstance(a, Mapping)]

        # ONE delegated precedence call per item; see run_analytics_sources.attempt_phase_usage.
        phase_usage = sources.attempt_phase_usage(item, base)
        exec_cost, exec_tokens = phase_usage["execute"]
        verify_cost, verify_tokens = phase_usage["verify"]

        # A verify measurement is NOT-APPLICABLE when no attempt carried a verify artifact at all,
        # and MISSING when one did but produced no number. The difference is visible only here,
        # which is why it is computed from the attempts rather than from the absent value.
        verify_attempted = any(
            ("verify_log" in a) or ("verify_cost" in a) or ("verify_tokens" in a)
            for a in attempts
        )

        exec_usage = _usage_for_phase(
            exec_cost,
            exec_tokens,
            applicable=bool(attempts),
            absent_note="no-attempt-usage" if attempts else "no-attempts",
        )
        verify_usage = _usage_for_phase(
            verify_cost,
            verify_tokens,
            applicable=verify_attempted,
            absent_note="no-verify-phase",
        )

        spans = _attempt_intervals(attempts)
        all_spans.extend(spans)

        for index, attempt in enumerate(attempts, 1):
            number = attempt.get("number")
            attempt_no = number if isinstance(number, int) else index
            is_recovery = bool(attempt.get("recovery"))
            attempt_phase = Phase.RECOVERY if is_recovery else item_phase
            att_tokens = (
                attempt.get("tokens")
                if isinstance(attempt.get("tokens"), Mapping)
                else None
            )
            raw_att_cost = attempt.get("cost")
            att_cost = (
                float(raw_att_cost)
                if isinstance(raw_att_cost, (int, float))
                and not isinstance(raw_att_cost, bool)
                else None
            )
            att_usage = _usage_for_phase(
                att_cost,
                att_tokens,
                applicable=True,
                absent_note="no-attempt-usage",
            )

            start = _epoch(attempt.get("started_at"))
            end = _epoch(attempt.get("ended_at"))
            if start is not None and end is not None and end >= start:
                att_time = schema.TimeAccounting(
                    wall_seconds=measured(end - start, "elapsed"),
                    observed_activity_seconds=measured(end - start, "single-interval"),
                    overlap_seconds=measured(0.0, "single-interval"),
                    unattributed_seconds=measured(0.0, "single-interval"),
                )
            else:
                reason = "attempt-not-closed" if start is not None else "no-interval"
                att_time = schema.TimeAccounting(
                    wall_seconds=missing(reason),
                    observed_activity_seconds=missing(reason),
                    overlap_seconds=missing(reason),
                    unattributed_seconds=missing(reason),
                )

            result = schema.check_conservation(att_usage)
            conservation.append(result)
            flags: list[str] = []
            if not result.holds:
                flags.append("conservation-violation")
            if is_recovery:
                flags.append("recovery-attempt")

            # Resolve model per attempt via shared resolver. An attempt-grain fact is
            # deliberately executor-side (review, execute and recovery attempt phases map to
            # the execute chain) while the verifier's model stays on the Phase.VERIFY phase
            # fact, preserving the fact count and RunFacts shape.
            resolved_att_m, _ = schema.resolve_attempt_model(
                attempt, state, role="execute"
            )
            att_model = _model_label(resolved_att_m)

            facts.append(
                Fact(
                    grain=Grain.ATTEMPT,
                    run_id=run_id,
                    set_id=set_id,
                    ipd_id6=id6,
                    position=position,
                    attempt=attempt_no,
                    phase=attempt_phase,
                    source="state",
                    driver_generation=generation,
                    host=host,
                    model=att_model,
                    outcome=outcome,
                    usage=att_usage,
                    time=att_time,
                    started_at=_iso(attempt.get("started_at")),
                    ended_at=_iso(attempt.get("ended_at")),
                    quality_flags=tuple(flags),
                )
            )

        # PHASE grain: execute and verify kept separate, which existing run summaries already do and
        # the fact schema must retain rather than merging into one number.
        for phase, usage, phase_model in (
            (
                Phase.EXECUTE if item_phase is Phase.EXECUTE else item_phase,
                exec_usage,
                model,
            ),
            (Phase.VERIFY, verify_usage, verify_model),
        ):
            facts.append(
                Fact(
                    grain=Grain.PHASE,
                    run_id=run_id,
                    set_id=set_id,
                    ipd_id6=id6,
                    position=position,
                    phase=phase,
                    source="state",
                    driver_generation=generation,
                    host=host,
                    model=phase_model,
                    outcome=outcome,
                    usage=usage,
                )
            )

        item_usage = schema.merge_usage([exec_usage, verify_usage])
        per_item_usage.append(item_usage)
        item_time = schema.account_intervals(
            spans,
            wall_start=min(s for s, _ in spans) if spans else None,
            wall_end=max(e for _, e in spans) if spans else None,
        )
        facts.append(
            Fact(
                grain=Grain.IPD,
                run_id=run_id,
                set_id=set_id,
                ipd_id6=id6,
                position=position,
                phase=item_phase,
                source="state",
                driver_generation=generation,
                host=host,
                model=model,
                outcome=outcome,
                usage=item_usage,
                time=item_time,
                quality_flags=("ok",) if status in _TERMINAL_OK else (),
            )
        )

    # EVENT grain: SHAPE ONLY, never payload content. The event allowlist deliberately carries
    # payload_byte_count/payload_field_count and no payload, so a fact records that an event was N
    # bytes with M fields and never what those fields said.
    parse_errors = 0
    event_count = 0
    startup_event_record: Mapping[str, Any] | None = None
    events_path = base / sources.ARTIFACT_NAMES["events"]
    for lineno, parsed in sources.iter_event_lines(events_path):
        if parsed is None:
            parse_errors += 1
            continue
        event_count += 1
        if parsed.get("event") == "run-startup-timings":
            if startup_event_record is None or (
                startup_event_record.get("invocation_kind") == "resume"
                and parsed.get("invocation_kind") != "resume"
            ):
                startup_event_record = parsed
        facts.append(
            Fact(
                grain=Grain.EVENT,
                run_id=run_id,
                # The line ordinal is what makes each event a DISTINCT identity. Without it every
                # event in a run shares one identity and deduplication discards all but the first;
                # that was a measured defect here, caught by a two-valid-line fixture.
                sequence=lineno,
                phase=Phase.UNKNOWN,
                source="events",
                driver_generation=generation,
                host=host,
                outcome=_label(parsed.get("event"), default="unknown"),
                started_at=_iso(parsed.get("at")),
                usage=Usage(components={}, cost=not_applicable("event-has-no-cost")),
            )
        )
    if parse_errors:
        warnings.append("event-line-unparseable")

    _outcomes, outcome_warnings = sources.read_outcomes(base)
    warnings.extend(outcome_warnings)
    _telemetry, telemetry_warnings = sources.read_telemetry_events(base)
    warnings.extend(telemetry_warnings)

    # RUN grain. Wall time comes from created_at/updated_at when both are present; activity time is
    # the UNION of the attempt intervals, so overlap and unattributed time are visible rather than
    # smoothed. The three are never forced to reconcile.
    created = _epoch(state.get("created_at"))
    updated = _epoch(state.get("updated_at"))
    run_time = schema.account_intervals(all_spans, wall_start=created, wall_end=updated)
    startup_values, startup_source = _extract_startup_timing_values(
        state, startup_event_record
    )
    if startup_values:
        run_time = replace(
            run_time,
            **{k: measured(v, startup_source) for k, v in startup_values.items()},
        )
    run_usage = (
        schema.merge_usage(per_item_usage)
        if per_item_usage
        else Usage(components={}, cost=missing("no-queue-items"))
    )

    run_flags: list[str] = []
    if parse_errors:
        run_flags.append("partial-events")
    if not inventory.artifacts.get("telemetry"):
        run_flags.append("no-telemetry")
    if any(not r.holds for r in conservation):
        run_flags.append("conservation-violation")
    run_flags.extend(_token_absence_flags(queue_items, run_usage))

    facts.append(
        Fact(
            grain=Grain.RUN,
            run_id=run_id,
            phase=Phase.UNKNOWN,
            source="state",
            driver_generation=generation,
            host=host,
            model=model,
            outcome="complete" if inventory.queue_length else "empty",
            usage=run_usage,
            time=run_time,
            started_at=_iso(state.get("created_at")),
            ended_at=_iso(state.get("updated_at")),
            quality_flags=tuple(run_flags),
        )
    )

    deduped, dropped = schema.deduplicate(facts)
    warnings.extend(dropped)

    quality = schema.summarize_quality(
        run_id,
        deduped,
        parse_error_count=parse_errors,
        warnings=warnings,
        is_complete=bool(
            inventory.artifacts.get("state") and inventory.artifacts.get("events")
        )
        and parse_errors == 0,
    )

    return RunFacts(
        run_id=run_id,
        inventory=inventory,
        facts=tuple(deduped),
        quality=quality,
        conservation=tuple(conservation),
    )


def _accumulate_token_mapping(
    target: dict[str, int],
    raw_tokens: Mapping[str, Any],
) -> None:
    """Merge one stored token dict into *target*, matching ``run_viewer.extract_step_usage``."""

    def _num(val: Any) -> int:
        if isinstance(val, Mapping):
            return sum(
                int(x)
                for x in val.values()
                if isinstance(x, (int, float)) and not isinstance(x, bool)
            )
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            return int(val)
        return 0

    a_in = _num(raw_tokens.get("input"))
    a_out = _num(raw_tokens.get("output"))
    a_cache = _num(raw_tokens.get("cache"))
    for k, v in raw_tokens.items():
        if isinstance(v, Mapping):
            target[str(k)] = target.get(str(k), 0) + _num(v)
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            if k == "total":
                target["total"] = target.get("total", 0) + max(
                    int(v), a_in + a_out + a_cache
                )
            else:
                target[str(k)] = target.get(str(k), 0) + int(v)
    if "total" not in raw_tokens and (a_in + a_out + a_cache) > 0:
        target["total"] = target.get("total", 0) + (a_in + a_out + a_cache)


def _aggregate_turn_steps_usage(
    steps: Sequence[Mapping[str, Any]],
) -> tuple[float | None, dict[str, int]]:
    """Aggregate fallback cost and token counts from indexed ``turn_steps`` rows."""
    total_cost = 0.0
    has_cost = False
    tokens_agg = {"total": 0, "input": 0, "output": 0, "cache": 0, "reasoning": 0}
    has_tokens = False

    for step in steps:
        raw_cost = step.get("cost_amount")
        if raw_cost is not None and not isinstance(raw_cost, bool):
            try:
                val = float(raw_cost)
                if math.isfinite(val):
                    total_cost += val
                    has_cost = True
            except (ValueError, TypeError):
                pass

        t_in = step.get("tokens_input")
        t_out = step.get("tokens_output")
        t_cr = step.get("tokens_cache_read")
        t_cw = step.get("tokens_cache_write")
        t_reas = step.get("tokens_reasoning")
        t_tot = step.get("tokens_total")
        if any(v is not None for v in (t_in, t_out, t_cr, t_cw, t_reas, t_tot)):
            has_tokens = True
            inp = int(t_in or 0)
            out = int(t_out or 0)
            cache_val = int(t_cr or 0) + int(t_cw or 0)
            reas = int(t_reas or 0)
            min_tot = inp + out + cache_val
            if t_tot is None:
                tot = inp + out + cache_val + reas
            else:
                tot = max(int(t_tot), min_tot)
            tokens_agg["input"] += inp
            tokens_agg["output"] += out
            tokens_agg["cache"] += cache_val
            tokens_agg["reasoning"] += reas
            tokens_agg["total"] += tot

    cost_res = round(total_cost, 4) if has_cost else None
    tok_res = {k: v for k, v in tokens_agg.items() if v > 0} if has_tokens else {}
    return cost_res, tok_res


def _phase_usage_from_index(
    merged_attempts: Sequence[Mapping[str, Any]],
    position: int | None,
    steps_by_pos_att: Mapping[tuple[int, int], Sequence[Mapping[str, Any]]],
    steps_by_pos: Mapping[int, Sequence[Mapping[str, Any]]],
) -> tuple[float | None, dict[str, int], float | None, dict[str, int], bool]:
    """Compute execute/verify phase usage from indexed attempts with ``turn_steps`` fallback."""
    exec_cost: float | None = None
    exec_tokens: dict[str, int] = {}
    verify_cost: float | None = None
    verify_tokens: dict[str, int] = {}
    has_verify_steps = False

    for att_idx, att in enumerate(merged_attempts, 1):
        raw_num = att.get("number")
        att_num = raw_num if isinstance(raw_num, int) else att_idx
        att_steps = (
            steps_by_pos_att.get((position, att_num), ())
            if position is not None
            else ()
        )
        non_verify_steps = [
            s for s in att_steps if str(s.get("turn_role") or "") != "verify"
        ]
        verify_steps = [
            s for s in att_steps if str(s.get("turn_role") or "") == "verify"
        ]
        if verify_steps:
            has_verify_steps = True

        raw_cost = att.get("cost")
        att_cost = (
            float(raw_cost)
            if isinstance(raw_cost, (int, float)) and not isinstance(raw_cost, bool)
            else None
        )
        att_toks = att.get("tokens") if isinstance(att.get("tokens"), Mapping) else None
        if att_cost is not None or att_toks:
            if att_cost is not None:
                exec_cost = (exec_cost or 0.0) + att_cost
            if att_toks:
                _accumulate_token_mapping(exec_tokens, att_toks)
        elif non_verify_steps:
            c, t = _aggregate_turn_steps_usage(non_verify_steps)
            if c is not None:
                exec_cost = (exec_cost or 0.0) + c
            for k, v in t.items():
                exec_tokens[k] = exec_tokens.get(k, 0) + v

        raw_v_cost = att.get("verify_cost")
        v_cost = (
            float(raw_v_cost)
            if isinstance(raw_v_cost, (int, float)) and not isinstance(raw_v_cost, bool)
            else None
        )
        v_toks = (
            att.get("verify_tokens")
            if isinstance(att.get("verify_tokens"), Mapping)
            else None
        )
        if v_cost is not None or v_toks:
            if v_cost is not None:
                verify_cost = (verify_cost or 0.0) + v_cost
            if v_toks:
                _accumulate_token_mapping(verify_tokens, v_toks)
        elif verify_steps:
            c, t = _aggregate_turn_steps_usage(verify_steps)
            if c is not None:
                verify_cost = (verify_cost or 0.0) + c
            for k, v in t.items():
                verify_tokens[k] = verify_tokens.get(k, 0) + v

    if (
        exec_cost is None
        and not exec_tokens
        and verify_cost is None
        and not verify_tokens
        and position is not None
    ):
        pos_steps = steps_by_pos.get(position, ())
        if pos_steps:
            pos_verify = [
                s for s in pos_steps if str(s.get("turn_role") or "") == "verify"
            ]
            pos_non_verify = [
                s for s in pos_steps if str(s.get("turn_role") or "") != "verify"
            ]
            if pos_verify:
                has_verify_steps = True
                vc, vt = _aggregate_turn_steps_usage(pos_verify)
                if vc is not None:
                    verify_cost = vc
                verify_tokens.update(vt)
            if pos_non_verify:
                ec, et = _aggregate_turn_steps_usage(pos_non_verify)
                if ec is not None:
                    exec_cost = ec
                exec_tokens.update(et)

    e_cost_res = round(exec_cost, 4) if exec_cost is not None else None
    v_cost_res = round(verify_cost, 4) if verify_cost is not None else None
    e_tok_res = {k: v for k, v in exec_tokens.items() if v > 0}
    v_tok_res = {k: v for k, v in verify_tokens.items() if v > 0}
    return e_cost_res, e_tok_res, v_cost_res, v_tok_res, has_verify_steps


def build_run_facts_from_index(
    conn: sqlite3.Connection,
    run_id: str,
    *,
    run_dir: Path | str | None = None,
) -> RunFacts:
    """Normalize ONE indexed run from SQLite through ``artifact_meta`` without disk re-parsing.

    Reads all nine run tables via :func:`agent_workflows.artifact_meta.load_indexed_run_bundle`
    and never reads ``state.json``, ``events.jsonl``, or session logs from disk.
    """
    del run_dir
    from agent_workflows import artifact_meta

    bundle = artifact_meta.load_indexed_run_bundle(conn, run_id)
    if bundle is None:
        inventory = sources.RunInventory(
            run_id=run_id,
            generation=sources.GENERATION_UNKNOWN,
            host=sources.GENERATION_UNKNOWN,
            schema_version=None,
            artifacts={},
            warnings=("state-unreadable",),
            readable=False,
        )
        return RunFacts(
            run_id=run_id,
            inventory=inventory,
            facts=(),
            quality=QualitySummary(
                run_id=run_id,
                warnings=("state-unreadable",),
                is_complete=False,
            ),
        )

    run_row = bundle.run
    effective_run_id = str(run_row.get("run_id") or run_id)

    raw_driver = run_row.get("driver")
    generation = (
        str(raw_driver).strip()
        if isinstance(raw_driver, str) and raw_driver.strip()
        else sources.GENERATION_UNKNOWN
    )
    host = sources.generation_host(generation)
    if host == sources.GENERATION_UNKNOWN:
        raw_host = run_row.get("host")
        if isinstance(raw_host, str) and raw_host.strip():
            host = raw_host.strip()

    run_extra = (
        run_row.get("extra") if isinstance(run_row.get("extra"), Mapping) else {}
    )
    run_options = (
        run_row.get("options") if isinstance(run_row.get("options"), Mapping) else {}
    )
    state_view: dict[str, Any] = {
        "run_id": effective_run_id,
        "created_at": run_row.get("created_at"),
        "updated_at": run_row.get("updated_at"),
        "options": run_options,
    }
    if isinstance(run_extra.get("startup_timings"), Mapping):
        state_view["startup_timings"] = run_extra["startup_timings"]

    artifacts = {
        "state": True,
        "events": bool(bundle.events),
        "ledger": bool(bundle.file_roles.get("ledger")),
        "report": bool(bundle.file_roles.get("report")),
        "decisions": bool(bundle.file_roles.get("decisions")),
        "outcomes": bool(bundle.outcomes),
        "prompts": bool(bundle.file_roles.get("prompts")),
        "sessions": bool(bundle.file_roles.get("sessions")),
        "telemetry": bool(bundle.telemetry),
    }

    total_attempts = sum(
        len(item.get("attempts") or [])
        for item in bundle.items
        if isinstance(item, Mapping)
    )
    inv_warnings: list[str] = []
    if generation == sources.GENERATION_UNKNOWN:
        inv_warnings.append("unknown-driver-generation")
    if not artifacts["events"]:
        inv_warnings.append("no-events-stream")

    raw_schema_ver = run_row.get("schema_version")
    schema_version = (
        raw_schema_ver
        if isinstance(raw_schema_ver, int) and not isinstance(raw_schema_ver, bool)
        else None
    )
    inventory = sources.RunInventory(
        run_id=effective_run_id,
        generation=generation,
        host=host,
        schema_version=schema_version,
        artifacts=artifacts,
        queue_length=len(bundle.items),
        attempt_count=total_attempts,
        warnings=tuple(inv_warnings),
        readable=True,
    )

    model = _model_of(state_view)
    verify_model = _verify_model_of(state_view, model)
    warnings: list[str] = list(inventory.warnings)

    steps_by_pos_att: dict[tuple[int, int], list[Mapping[str, Any]]] = {}
    steps_by_pos: dict[int, list[Mapping[str, Any]]] = {}
    for step in bundle.turn_steps:
        if not isinstance(step, Mapping):
            continue
        s_pos = step.get("item_position")
        s_att = step.get("attempt_no")
        if isinstance(s_pos, int):
            steps_by_pos.setdefault(s_pos, []).append(step)
            if isinstance(s_att, int):
                steps_by_pos_att.setdefault((s_pos, s_att), []).append(step)

    facts: list[Fact] = []
    conservation: list[schema.ConservationResult] = []
    per_item_usage: list[Usage] = []
    all_spans: list[tuple[float, float]] = []
    normalized_queue_items: list[dict[str, Any]] = []

    for item in bundle.items:
        if not isinstance(item, Mapping):
            continue
        id6 = _label(item.get("id6"))
        set_id = _label(item.get("set_id"))
        raw_pos = item.get("position")
        position = (
            raw_pos
            if isinstance(raw_pos, int) and not isinstance(raw_pos, bool)
            else None
        )
        item_phase = _phase_of(item)
        status = str(item.get("item_status") or "").strip().lower()
        outcome = _label(status, default="unknown")

        raw_attempts = [
            a for a in (item.get("attempts") or []) if isinstance(a, Mapping)
        ]
        merged_attempts: list[dict[str, Any]] = []
        for idx, attempt in enumerate(raw_attempts, 1):
            att_extra = (
                attempt.get("extra")
                if isinstance(attempt.get("extra"), Mapping)
                else {}
            )
            att_merged: dict[str, Any] = dict(att_extra)
            for col_key in (
                "id6",
                "action",
                "model",
                "model_source",
                "verify_model",
                "started_at",
                "ended_at",
                "disposition",
            ):
                val = attempt.get(col_key)
                if val is not None:
                    att_merged[col_key] = val
            att_no_raw = attempt.get("attempt_no")
            att_merged["number"] = (
                att_no_raw
                if isinstance(att_no_raw, int) and not isinstance(att_no_raw, bool)
                else idx
            )
            merged_attempts.append(att_merged)

        normalized_queue_items.append(
            {
                "status": status,
                "action": item.get("action"),
                "attempts": merged_attempts,
            }
        )

        exec_cost, exec_tokens, verify_cost, verify_tokens, has_verify_steps = (
            _phase_usage_from_index(
                merged_attempts, position, steps_by_pos_att, steps_by_pos
            )
        )
        verify_attempted = (
            any(
                ("verify_log" in a) or ("verify_cost" in a) or ("verify_tokens" in a)
                for a in merged_attempts
            )
            or (verify_cost is not None)
            or bool(verify_tokens)
            or has_verify_steps
        )

        exec_usage = _usage_for_phase(
            exec_cost,
            exec_tokens,
            applicable=bool(merged_attempts),
            absent_note="no-attempt-usage" if merged_attempts else "no-attempts",
        )
        verify_usage = _usage_for_phase(
            verify_cost,
            verify_tokens,
            applicable=verify_attempted,
            absent_note="no-verify-phase",
        )

        spans = _attempt_intervals(merged_attempts)
        all_spans.extend(spans)

        for index, attempt in enumerate(merged_attempts, 1):
            number = attempt.get("number")
            attempt_no = number if isinstance(number, int) else index
            is_recovery = bool(attempt.get("recovery"))
            attempt_phase = Phase.RECOVERY if is_recovery else item_phase
            att_tokens = (
                attempt.get("tokens")
                if isinstance(attempt.get("tokens"), Mapping)
                else None
            )
            raw_att_cost = attempt.get("cost")
            att_cost = (
                float(raw_att_cost)
                if isinstance(raw_att_cost, (int, float))
                and not isinstance(raw_att_cost, bool)
                else None
            )
            att_usage = _usage_for_phase(
                att_cost,
                att_tokens,
                applicable=True,
                absent_note="no-attempt-usage",
            )

            start = _epoch(attempt.get("started_at"))
            end = _epoch(attempt.get("ended_at"))
            if start is not None and end is not None and end >= start:
                att_time = schema.TimeAccounting(
                    wall_seconds=measured(end - start, "elapsed"),
                    observed_activity_seconds=measured(end - start, "single-interval"),
                    overlap_seconds=measured(0.0, "single-interval"),
                    unattributed_seconds=measured(0.0, "single-interval"),
                )
            else:
                reason = "attempt-not-closed" if start is not None else "no-interval"
                att_time = schema.TimeAccounting(
                    wall_seconds=missing(reason),
                    observed_activity_seconds=missing(reason),
                    overlap_seconds=missing(reason),
                    unattributed_seconds=missing(reason),
                )

            result = schema.check_conservation(att_usage)
            conservation.append(result)
            flags: list[str] = []
            if not result.holds:
                flags.append("conservation-violation")
            if is_recovery:
                flags.append("recovery-attempt")

            resolved_att_m, _ = schema.resolve_attempt_model(
                attempt, state_view, role="execute"
            )
            att_model = _model_label(resolved_att_m)

            facts.append(
                Fact(
                    grain=Grain.ATTEMPT,
                    run_id=effective_run_id,
                    set_id=set_id,
                    ipd_id6=id6,
                    position=position,
                    attempt=attempt_no,
                    phase=attempt_phase,
                    source="state",
                    driver_generation=generation,
                    host=host,
                    model=att_model,
                    outcome=outcome,
                    usage=att_usage,
                    time=att_time,
                    started_at=_iso(attempt.get("started_at")),
                    ended_at=_iso(attempt.get("ended_at")),
                    quality_flags=tuple(flags),
                )
            )

        for phase, usage, phase_model in (
            (
                Phase.EXECUTE if item_phase is Phase.EXECUTE else item_phase,
                exec_usage,
                model,
            ),
            (Phase.VERIFY, verify_usage, verify_model),
        ):
            facts.append(
                Fact(
                    grain=Grain.PHASE,
                    run_id=effective_run_id,
                    set_id=set_id,
                    ipd_id6=id6,
                    position=position,
                    phase=phase,
                    source="state",
                    driver_generation=generation,
                    host=host,
                    model=phase_model,
                    outcome=outcome,
                    usage=usage,
                )
            )

        item_usage = schema.merge_usage([exec_usage, verify_usage])
        per_item_usage.append(item_usage)
        item_time = schema.account_intervals(
            spans,
            wall_start=min(s for s, _ in spans) if spans else None,
            wall_end=max(e for _, e in spans) if spans else None,
        )
        facts.append(
            Fact(
                grain=Grain.IPD,
                run_id=effective_run_id,
                set_id=set_id,
                ipd_id6=id6,
                position=position,
                phase=item_phase,
                source="state",
                driver_generation=generation,
                host=host,
                model=model,
                outcome=outcome,
                usage=item_usage,
                time=item_time,
                quality_flags=("ok",) if status in _TERMINAL_OK else (),
            )
        )

    startup_event_record: Mapping[str, Any] | None = None
    for ev in bundle.events:
        if not isinstance(ev, Mapping):
            continue
        payload = ev.get("payload") if isinstance(ev.get("payload"), Mapping) else {}
        event_name = ev.get("event") or payload.get("event")
        at_val = ev.get("at") or payload.get("at")
        ordinal = ev.get("ordinal")
        if event_name == "run-startup-timings":
            if startup_event_record is None or (
                startup_event_record.get("invocation_kind") == "resume"
                and payload.get("invocation_kind") != "resume"
            ):
                startup_event_record = payload
        facts.append(
            Fact(
                grain=Grain.EVENT,
                run_id=effective_run_id,
                sequence=ordinal if isinstance(ordinal, int) else None,
                phase=Phase.UNKNOWN,
                source="events",
                driver_generation=generation,
                host=host,
                outcome=_label(event_name, default="unknown"),
                started_at=_iso(at_val),
                usage=Usage(components={}, cost=not_applicable("event-has-no-cost")),
            )
        )

    created = _epoch(state_view.get("created_at"))
    updated = _epoch(state_view.get("updated_at"))
    run_time = schema.account_intervals(all_spans, wall_start=created, wall_end=updated)
    startup_values, startup_source = _extract_startup_timing_values(
        state_view, startup_event_record
    )
    if startup_values:
        run_time = replace(
            run_time,
            **{k: measured(v, startup_source) for k, v in startup_values.items()},
        )
    run_usage = (
        schema.merge_usage(per_item_usage)
        if per_item_usage
        else Usage(components={}, cost=missing("no-queue-items"))
    )

    run_flags: list[str] = []
    if not inventory.artifacts.get("telemetry"):
        run_flags.append("no-telemetry")
    if any(not r.holds for r in conservation):
        run_flags.append("conservation-violation")
    run_flags.extend(_token_absence_flags(normalized_queue_items, run_usage))

    facts.append(
        Fact(
            grain=Grain.RUN,
            run_id=effective_run_id,
            phase=Phase.UNKNOWN,
            source="state",
            driver_generation=generation,
            host=host,
            model=model,
            outcome="complete" if inventory.queue_length else "empty",
            usage=run_usage,
            time=run_time,
            started_at=_iso(state_view.get("created_at")),
            ended_at=_iso(state_view.get("updated_at")),
            quality_flags=tuple(run_flags),
        )
    )

    deduped, dropped = schema.deduplicate(facts)
    warnings.extend(dropped)

    quality = schema.summarize_quality(
        effective_run_id,
        deduped,
        parse_error_count=0,
        warnings=warnings,
        is_complete=bool(
            inventory.artifacts.get("state") and inventory.artifacts.get("events")
        ),
    )

    return RunFacts(
        run_id=effective_run_id,
        inventory=inventory,
        facts=tuple(deduped),
        quality=quality,
        conservation=tuple(conservation),
    )


# --- The privacy boundary: consumed, never reimplemented ----------------------------------------
def _metric_payload(fact: Fact, *, event_count: int | None = None) -> dict[str, Any]:
    """One fact rendered into the allowlist's OWN vocabulary, ready for the projector.

    Only allowlisted key NAMES appear here, and every absent value is OMITTED rather than zero-filled,
    which is what keeps the persisted form from asserting a count nobody observed. Deliberately does
    NOT sanitize anything: the projector is the boundary, and a filter here would be a second one.

    ``event_count`` is supplied by :func:`project_run_facts` for the RUN grain ONLY, and is ``None``
    for every other grain and for a run whose event stream is ABSENT. See that function for why the
    count is derived there rather than read off a fact field.
    """

    payload: dict[str, Any] = {
        "run_id": fact.run_id,
        "phase": fact.phase.value,
        "driver_generation": fact.driver_generation,
        "host_kind": fact.host,
        "status": fact.outcome or "unknown",
    }
    if fact.set_id:
        payload["set_id"] = fact.set_id
    if fact.ipd_id6:
        payload["ipd_id6"] = fact.ipd_id6
    if fact.position is not None:
        payload["position"] = fact.position
    if fact.attempt is not None:
        payload["attempt"] = fact.attempt
    if fact.model:
        payload["model"] = fact.model
    if fact.started_at:
        payload["started_at"] = fact.started_at
    if fact.ended_at:
        payload["ended_at"] = fact.ended_at

    components = fact.usage.component_numbers()
    if components:
        payload["tokens"] = components
    total = fact.usage.total
    if total.is_present:
        payload["token_total"] = total.as_number()
    if fact.usage.cost.is_present:
        payload["cost"] = fact.usage.cost.as_number()
        payload["cost_currency"] = fact.usage.cost_currency
        # ALWAYS False in this layer, and that is a deliberate reading of the field rather than a
        # stub. `cost_is_estimate` distinguishes money a PRICE TABLE estimated from money a provider
        # RECORDED; this layer only ever reads recorded costs, and Order 06 owns effective-dated
        # pricing. Deriving the flag from `Provenance.DERIVED` would be wrong twice over: a SUM of
        # recorded costs is still recorded money, so summing an item's execute and verify costs would
        # relabel real spend as an estimate and every aggregate above it would inherit the lie.
        payload["cost_is_estimate"] = False

    for key, value in (
        ("wall_seconds", fact.time.wall_seconds),
        ("observed_activity_seconds", fact.time.observed_activity_seconds),
        ("overlap_seconds", fact.time.overlap_seconds),
        ("unattributed_seconds", fact.time.unattributed_seconds),
        ("startup_to_first_output_seconds", fact.time.startup_to_first_output_seconds),
        (
            "startup_to_first_question_seconds",
            fact.time.startup_to_first_question_seconds,
        ),
        (
            "startup_to_first_execution_seconds",
            fact.time.startup_to_first_execution_seconds,
        ),
        (
            "first_output_to_first_question_seconds",
            fact.time.first_output_to_first_question_seconds,
        ),
        (
            "first_question_to_first_execution_seconds",
            fact.time.first_question_to_first_execution_seconds,
        ),
        (
            "first_output_to_first_execution_seconds",
            fact.time.first_output_to_first_execution_seconds,
        ),
    ):
        if value.is_present:
            payload[key] = value.as_number()

    # OMITTED, NEVER ZERO-FILLED, and the caller decides which it is: `None` here means this grain
    # has no event stream to count, while `0` is a real measurement (a run whose events file exists
    # and holds no parseable line). Writing 0 for the first would assert a count nobody observed,
    # which is exactly what this function's docstring forbids.
    if event_count is not None:
        payload["event_count"] = event_count

    if fact.quality_flags:
        payload["quality_flags"] = list(fact.quality_flags)
    return payload


def _event_payload(fact: Fact) -> dict[str, Any]:
    """One EVENT-grain fact in the narrower event allowlist's vocabulary: shape, never content."""

    payload: dict[str, Any] = {
        "event_type": fact.outcome or "unknown",
        "phase": fact.phase.value,
    }
    if fact.sequence is not None:
        payload["sequence"] = fact.sequence
    if fact.started_at:
        payload["timestamp"] = fact.started_at
    if fact.quality_flags:
        payload["quality_flags"] = list(fact.quality_flags)
    return payload


def project_run_facts(run_facts: RunFacts) -> dict[str, Any]:
    """Route EVERY grain through Order 02's projector and return the projected table.

    THIS IS THE ONLY PLACE FACTS BECOME PERSISTABLE, and it adds no filtering of its own: it calls
    ``privacy.project_metric_facts`` / ``privacy.project_event_facts`` and lets a refused key RAISE.
    Raising is the point. A projector that dropped an unknown key would let this module believe its
    fact was persisted whole, and the difference between "refused" and "dropped" is the difference
    between a boundary a test can prove and one it cannot.

    Raises :class:`agent_workflows.run_analytics_privacy.PrivacyRefusal` for a fact carrying a key or
    a value type the allowlist does not name.

    ``event_count`` IS DERIVED HERE, on the RUN grain only, as the number of event-grain facts this
    same table already holds. Derived rather than re-measured for the reason the module docstring
    gives about precedence: a second count read from the file would agree with this one on the day it
    was written and diverge after the first change to event parsing or deduplication. A run whose
    ``events.jsonl`` is ABSENT gets NO key at all, because a run that could not record events has
    nothing to count and a zero there would be a fabricated observation; a run whose file EXISTS and
    yields no parseable line legitimately counts 0, and the ``partial-events`` quality flag already
    says why.
    """

    has_event_stream = bool(run_facts.inventory.artifacts.get("events"))
    event_total = sum(1 for f in run_facts.facts if f.grain is Grain.EVENT)

    projected: dict[str, list[dict[str, Any]]] = {}
    for fact in run_facts.facts:
        if fact.grain is Grain.EVENT:
            projected.setdefault("event", []).append(
                privacy.project_event_facts(_event_payload(fact))
            )
            continue
        count = event_total if (fact.grain is Grain.RUN and has_event_stream) else None
        projected.setdefault(fact.grain.value, []).append(
            privacy.project_metric_facts(_metric_payload(fact, event_count=count))
        )
    return projected


def _cache_facts_from_run_facts(
    run_facts: RunFacts,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[str], list[str]]:
    """Project *run_facts* through the single privacy boundary and assemble cache-entry flags."""
    projected = project_run_facts(run_facts)

    run_grain = projected.get("run") or []
    metric_facts = run_grain[0] if run_grain else {}
    event_facts = projected.get("event") or []

    quality_flags: list[str] = []
    if not run_facts.quality.is_complete:
        quality_flags.append("incomplete")
    if not run_facts.conservation_holds:
        quality_flags.append("conservation-violation")
    if run_facts.quality.missing_fields:
        quality_flags.append("has-missing-fields")
    if run_facts.quality.unavailable_fields:
        quality_flags.append("has-unavailable-fields")
    if run_facts.quality.not_applicable_fields:
        quality_flags.append("has-not-applicable-fields")

    return metric_facts, event_facts, quality_flags, list(run_facts.quality.warnings)


def build_cache_facts(
    run_dir: Path | str,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[str], list[str]]:
    """The ``build_facts`` callback ``run_analytics_cache.update_cache`` expects.

    Returns ``(metric_facts, event_facts, quality_flags, warnings)``. The RUN grain becomes
    ``metric_facts`` (one object, which is what the envelope holds) and the event grain becomes
    ``event_facts``; the finer grains are validated by the projector here and returned by
    :func:`build_run_facts` to callers, pending the envelope member that will carry them (see the
    module docstring).

    Every value in the returned mapping has already crossed the projector, so ``build_entry``
    projecting again is idempotent rather than a second boundary.
    """

    return _cache_facts_from_run_facts(build_run_facts(run_dir))


def build_cache_facts_from_index(
    conn: sqlite3.Connection,
    run_id: str,
    *,
    run_dir: Path | str | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[str], list[str]]:
    """SQLite-backed counterpart to :func:`build_cache_facts` reading via ``artifact_meta``.

    Returns ``(metric_facts, event_facts, quality_flags, warnings)`` projected through the
    same privacy boundary as :func:`build_cache_facts` without reparsing ``state.json``,
    ``events.jsonl``, or session logs from disk.
    """

    return _cache_facts_from_run_facts(
        build_run_facts_from_index(conn, run_id, run_dir=run_dir)
    )


# --- Corpus-level entry points ------------------------------------------------------------------
def ingest_corpus(
    run_dirs: Iterable[Path | str],
) -> tuple[list[RunFacts], list[str]]:
    """Ingest many runs, isolating each failure to its own run.

    Returns ``(per_run_facts, warning_labels)``. A run whose ingestion raises contributes a warning
    and NO facts; the sweep continues. That is what makes a corpus analyzable in the presence of one
    bad member, and it is the same containment ``update_cache`` applies at the cache layer.
    """

    results: list[RunFacts] = []
    warnings: list[str] = []
    for run_dir in run_dirs:
        try:
            results.append(build_run_facts(run_dir))
        except Exception:  # noqa: BLE001 - one run's failure must never end the sweep
            warnings.append("run-ingest-failed")
    return results, warnings


def conservation_survey(
    run_dirs: Iterable[Path | str],
) -> dict[str, Any]:
    """Run BOTH conservation forms over every attempt and report the comparison.

    THIS FUNCTION EXISTS TO MAKE THE MEASUREMENT REPRODUCIBLE RATHER THAN CITED. The all-components
    form is the implementation; the four-term form is the REJECTED one, kept executable so its
    failure can be demonstrated on the same data instead of asserted from a review note. On this
    repository's corpus at review the four-term form held 174 of 176 and failed for exactly the 2
    attempts carrying ``reasoning`` (deltas 2658 and 1120), while the all-components form held
    176 of 176.

    Returns the two counts plus, for each four-term failure, the identity and the exact delta, which
    is what makes the comparison auditable rather than a pair of totals.
    """

    all_components_ok = 0
    all_components_fail: list[dict[str, Any]] = []
    four_term_ok = 0
    four_term_fail: list[dict[str, Any]] = []
    checked = 0

    for run_dir in run_dirs:
        try:
            run_facts = build_run_facts(run_dir)
        except Exception:  # noqa: BLE001 - a damaged run must not end the survey
            continue
        for fact in run_facts.by_grain(Grain.ATTEMPT):
            if not fact.usage.total.is_present:
                continue
            checked += 1
            identity = {
                "run_id": fact.run_id,
                "ipd_id6": fact.ipd_id6,
                "attempt": fact.attempt,
            }
            open_result = schema.check_conservation(fact.usage)
            if open_result.holds:
                all_components_ok += 1
            else:
                all_components_fail.append({**identity, "delta": open_result.delta})
            four = schema.check_conservation_four_term(fact.usage)
            if four.holds:
                four_term_ok += 1
            else:
                four_term_fail.append(
                    {
                        **identity,
                        "delta": four.delta,
                        "reasoning": fact.usage.components["reasoning"].or_default(0)
                        if "reasoning" in fact.usage.components
                        else None,
                    }
                )

    return {
        "attempts_checked": checked,
        "all_components": {
            "form": "sum(every component except total) == total",
            "held": all_components_ok,
            "failed": len(all_components_fail),
            "failures": all_components_fail,
        },
        "four_term": {
            "form": "input + output + cache == total (REJECTED)",
            "held": four_term_ok,
            "failed": len(four_term_fail),
            "failures": four_term_fail,
        },
    }


def update_analytics_cache(
    run_dirs: Iterable[Path | str],
    *,
    repo: Path | str | None = None,
) -> Any:
    """Populate Order 02's cache from these runs, using its own ``update_cache`` and its projector.

    A thin composition on purpose. Freshness, locking, atomic publication and per-run failure
    isolation are Order 02's and are NOT reimplemented here; this function's whole contribution is
    supplying :func:`build_cache_facts` as the fact producer.
    """

    from agent_workflows import run_analytics_cache as cache

    return cache.update_cache(run_dirs, build_facts=build_cache_facts, repo=repo)


def _finite_nonneg_float(raw: Any) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    val = float(raw)
    if not math.isfinite(val) or val < 0.0:
        return None
    return val


def _extract_startup_timing_values(
    state: Mapping[str, Any] | None,
    event_record: Mapping[str, Any] | None = None,
) -> tuple[dict[str, float], str]:
    """Extract numeric startup-timing seconds from ``state['startup_timings']`` or an event."""
    raw_map: Mapping[str, Any] | None = None
    source = "state"
    if isinstance(state, Mapping) and isinstance(state.get("startup_timings"), Mapping):
        raw_map = state["startup_timings"]
        source = "state"
    elif isinstance(event_record, Mapping):
        raw_map = event_record
        source = "events"
    if raw_map is None:
        return {}, source

    extracted: dict[str, float] = {}
    for key in STARTUP_TIMING_METRIC_KEYS:
        val = _finite_nonneg_float(raw_map.get(key))
        if val is not None:
            extracted[key] = round(val, 6)

    # Derive any missing stage-to-stage deltas from cumulative fields when present.
    out_s = extracted.get("startup_to_first_output_seconds")
    q_s = extracted.get("startup_to_first_question_seconds")
    exec_s = extracted.get("startup_to_first_execution_seconds")
    if (
        "first_output_to_first_question_seconds" not in extracted
        and out_s is not None
        and q_s is not None
    ):
        extracted["first_output_to_first_question_seconds"] = round(
            max(0.0, q_s - out_s), 6
        )
    if (
        "first_question_to_first_execution_seconds" not in extracted
        and q_s is not None
        and exec_s is not None
    ):
        extracted["first_question_to_first_execution_seconds"] = round(
            max(0.0, exec_s - q_s), 6
        )
    if (
        "first_output_to_first_execution_seconds" not in extracted
        and out_s is not None
        and exec_s is not None
    ):
        extracted["first_output_to_first_execution_seconds"] = round(
            max(0.0, exec_s - out_s), 6
        )
    return extracted, source


def extract_startup_timings(
    state: Mapping[str, Any] | None,
    events_path: Path | str | None = None,
) -> dict[str, float]:
    """Extract startup timing measurements for one run from state and optional ``events.jsonl``."""
    values, _source = _extract_startup_timing_values(state, None)
    if values:
        return values
    if events_path is None:
        return {}
    ev_path = Path(events_path)
    if not ev_path.is_file():
        return {}
    chosen: Mapping[str, Any] | None = None
    for _lineno, parsed in sources.iter_event_lines(ev_path):
        if parsed is None or parsed.get("event") != "run-startup-timings":
            continue
        if chosen is None or (
            chosen.get("invocation_kind") == "resume"
            and parsed.get("invocation_kind") != "resume"
        ):
            chosen = parsed
    values, _source = _extract_startup_timing_values(None, chosen)
    return values


def _percentile(sorted_vals: Sequence[float], pct: float) -> float:
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    rank = (pct / 100.0) * (n - 1)
    lo = int(math.floor(rank))
    hi = int(math.ceil(rank))
    if lo == hi:
        return sorted_vals[lo]
    frac = rank - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


def summarize_startup_timings(
    records: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Aggregate startup latency statistics across analyzed runs.

    Accepts either cache entry dicts (carrying ``metric_facts``) or flat metric/timing mappings.
    Only runs that actually recorded a given stage participate in that stage's statistics.
    """
    buckets: dict[str, list[float]] = {k: [] for k in STARTUP_TIMING_METRIC_KEYS}
    runs_with_any = 0
    for rec in records:
        if not isinstance(rec, Mapping):
            continue
        facts = rec.get("metric_facts")
        src = facts if isinstance(facts, Mapping) else rec
        has_any = False
        for key in STARTUP_TIMING_METRIC_KEYS:
            val = _finite_nonneg_float(src.get(key))
            if val is not None:
                buckets[key].append(val)
                has_any = True
        if has_any:
            runs_with_any += 1

    metrics_out: dict[str, dict[str, Any]] = {}
    for key in STARTUP_TIMING_METRIC_KEYS:
        vals = sorted(buckets[key])
        if not vals:
            continue
        metrics_out[key] = {
            "count": len(vals),
            "min": round(vals[0], 3),
            "median": round(_percentile(vals, 50.0), 3),
            "p90": round(_percentile(vals, 90.0), 3),
            "max": round(vals[-1], 3),
        }

    return {
        "runs_analyzed": len(records),
        "runs_with_startup_timings": runs_with_any,
        "metrics": metrics_out,
    }

"""Handlers for the four analytics leaves under ``aw runs``: ``analyze``, ``query``, ``export``,
``submit``.

runanalytics Order 08 (`34mub-hud84`) E-03 / E-04 / E-06, then Order 09 (`75yig-dek22`) E-01. Stdlib only.

WHAT LIVES HERE AND WHAT DOES NOT. This module owns flag PRECEDENCE, exit codes, the browser-launch
seam, and turning a result into an `aw.agent/v1` record. It owns no analysis: ingestion is Order 05,
the cache is Order 02, statistics and findings are Order 06, the SPA and bundle are Order 07, and the
run-root resolver plus the reserved `analytics/` namespace are Order 01. Every path is resolved
THROUGH Order 01 (`runner_shared.state_root` / `analytics_root`, reached via the owning module's own
helper); the `.aw/records/runs` literal is never composed here.

IT OWNS NO PRIVACY POLICY EITHER, WHICH MATTERS MORE THAN THE REST OF THAT LIST. The export tiers,
the field allowlist, the archive defenses, the restricted https opener, the bundle validation, the
receipt shape and the consent predicate all live in `run_analytics_export` and
`run_analytics_submit`. This module translates an `argparse.Namespace` into a call and a result into
a record. A second copy of a privacy decision here would be a second thing to keep in sync, and the
one this Set exists to avoid getting wrong.

FOUR MUTATING VERBS NOW LIVE ON A NOUN DOCUMENTED READ-ONLY, AND EACH IS DECLARED RATHER THAN
SLIPPED IN. `aw runs` is "the READING half of the run surface"; the exceptions are the opt-in
`repair` verb, `analyze` (updates the analytics cache and publishes the report), `export` (writes a
bundle, and only under `--apply`) and `submit` (would transmit one; writes a local receipt). Each
carries `command_class="mutation"` in `command_surface.COMMAND_INVENTORY`, and
`cli._RUNS_DESCRIPTION` NAMES all four rather than counting them, because that count has already
been wrong twice. What keeps the claim honest is containment: every write lands inside the reserved,
gitignored `analytics/` tree, and Order 07's `publish_bundle` REFUSES a target outside it.

CONSENT IS AN ATTESTATION, NOT A PROMPT, AND NO CODE PATH HERE READS A TTY. Implemented spec
`20260815-51guk-gox88-01-51guk-gox88-honest-human-approval-attestation` replaced a `sys.stdin.isatty()` requirement plus
a typed confirmation with `--by-human`, reasoning that "an executing agent has no TTY, so it can
NEVER record an approval, even one the human explicitly gave in chat". `--yes` is NOT consent here
and is not even accepted by these two leaves: it preauthorizes expected mutations, and treating it as
consent would make a `raw` export or a transmission collateral damage of an unrelated invocation.

EXIT CODES ARE RECONCILED WITH THE AGENT SCHEMA, DELIBERATELY. Eight declarations in
`command_surface.COMMAND_INVENTORY` use a code above 2, so a higher code would not be unprecedented.
But `agent_schema.validate_agent_record` requires a result/summary/error record's `exit` to be in
(0, 1, 2), and both leaves emit agent records on every path. So both declare `(0, 1, 2)` and mean it:

    0  the work completed (or completed within a stated bound)
    1  a domain finding: `analyze --check`-style staleness, or a partial sweep that skipped a run
    2  cannot-run: a usage error, a disallowed query, a refused slice, or a failed launch

There is no path on which either leaf returns a code the record cannot carry, which is what makes the
declared contract checkable rather than aspirational.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from agent_workflows import run_analytics_query as query_mod
from agent_workflows.project_context import resolve_verb_repo_root
from agent_workflows.renderers import get_renderer
from agent_workflows.result_types import (
    CommandResult,
    ConflictingFlagsError,
    Evidence,
    NextAction,
    select_output,
)

__all__ = [
    "EXIT_OK",
    "EXIT_FINDINGS",
    "EXIT_CANNOT_RUN",
    "LaunchOutcome",
    "open_report",
    "set_launcher",
    "reset_launcher",
    "run_analyze",
    "run_query_leaf",
    "run_export_leaf",
    "run_submit_leaf",
]

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_CANNOT_RUN = 2


# --------------------------------------------------------------------------------------------------
# E-04: the browser-launch seam
# --------------------------------------------------------------------------------------------------
#
# THIS IS GREENFIELD AND THE SEAM IS THE WHOLE POINT. Measured: no `webbrowser` import, no
# `xdg-open` call and no comparable launcher exists anywhere in this package (`--open-questions` on
# another verb is unrelated), so there is no house pattern to copy and no existing test double.
#
# "Analysis without `--open` never launches anything" is therefore proven rather than asserted: the
# launcher is injectable, and the test installs a stub that FAILS if it is ever invoked. Inspecting
# the code and concluding it looks right is not evidence; a stub that raises is.


@dataclass(frozen=True)
class LaunchOutcome:
    """What a launch attempt did. ``supported=False`` is a documented outcome, not an error."""

    launched: bool
    supported: bool
    detail: str
    remedy: str = ""


#: The injected launcher, or None for the real one. Module-level rather than a parameter threaded
#: through every call, because the CLI entry point is reached from argparse and has no seam of its own.
_launcher: Callable[[Path], LaunchOutcome] | None = None


def set_launcher(launcher: Callable[[Path], LaunchOutcome] | None) -> None:
    """Install a launcher for tests. Pass None to restore the real one."""

    global _launcher
    _launcher = launcher


def reset_launcher() -> None:
    """Restore the real launcher. Kept separate so a test's cleanup reads unambiguously."""

    set_launcher(None)


def _default_launcher(path: Path) -> LaunchOutcome:
    """Open ``path`` with the platform's default handler, via stdlib ``webbrowser``.

    NO NEW RUNTIME DEPENDENCY: `webbrowser` is stdlib. It is imported INSIDE the function so the
    import itself is part of the guarded path, and so a module-level import cannot make the package
    appear to depend on a display.

    A missing browser is NOT an exception here; `webbrowser.open` returns False, which becomes a
    documented `supported=False` outcome carrying a remedy, because a headless machine is an ordinary
    environment rather than a failure of the request.
    """

    try:
        import webbrowser

        opened = webbrowser.open(path.as_uri())
    except Exception as exc:  # noqa: BLE001 - any launch failure is reported, never propagated
        return LaunchOutcome(
            launched=False,
            supported=False,
            detail=f"launch failed: {type(exc).__name__}",
            remedy=f"open the report manually: {path}",
        )
    if not opened:
        return LaunchOutcome(
            launched=False,
            supported=False,
            detail="no browser is available on this system",
            remedy=f"open the report manually: {path}",
        )
    return LaunchOutcome(
        launched=True, supported=True, detail="opened in the default browser"
    )


def open_report(path: Path) -> LaunchOutcome:
    """Launch the report, through the injected launcher when one is installed."""

    launcher = _launcher or _default_launcher
    return launcher(Path(path))


# --------------------------------------------------------------------------------------------------
# Shared helpers
# --------------------------------------------------------------------------------------------------


def _repo_root(args: argparse.Namespace) -> Path:
    return resolve_verb_repo_root(getattr(args, "dir", None))


def _repo_rel(path: Path | str, repo: Path | str, *, _pathmod: Any = os.path) -> str:
    """Format ``path`` relative to ``repo`` for display, without resolving symlinks.

    Section 9 and user rules require repo-relative paths rather than absolute paths,
    and symlinks (like ``latest/``) should be preserved rather than followed to internal version directories.
    The result always uses ``/`` separators: ``os.path.relpath`` emits ``\\`` on Windows, and a
    repo-relative path is rendered in POSIX form on every host so output is identical everywhere.
    """
    try:
        return _pathmod.relpath(path, repo).replace(_pathmod.sep, "/")
    except (ValueError, OSError):
        return str(path)


def _emit(result: CommandResult, args: argparse.Namespace) -> int:
    """Render ``result`` for whichever audience is active and return its exit code.

    One emission path for both leaves, so the human, `--json` and `--agent` renderings cannot drift
    apart, and so `--fields` projection (which reuses `agent_schema.filter_record_fields` inside
    `CommandResult.to_agent_record`) applies uniformly.
    """

    try:
        ctx = select_output(args)
    except ConflictingFlagsError as exc:
        print(f"error: {exc}")
        return EXIT_CANNOT_RUN
    return get_renderer(ctx).emit(result, ctx)


def _emit_query_agent(result: query_mod.QueryResult, args: argparse.Namespace) -> int:
    """Emit a query view as an `aw.agent/v1` ITEM STREAM plus a terminal summary record.

    WHY A STREAM RATHER THAN ONE RESULT RECORD, and this is the whole reason the view is usable at
    all. `CommandResult.to_agent_record` builds the COMPACT envelope, which deliberately omits
    `data`: it exists to keep a per-command record inside the enforced 1200-byte / 400-token budget.
    That is right for a status verb and useless for a query, because the payload IS the answer, so a
    compact record would report `emitted:3` and none of the three rows.

    The shipped mechanism for a long answer is already here: `AgentRenderer.render_stream` emits one
    `item` record per row and one `summary` carrying `total`/`emitted`/`omitted`/`complete` plus the
    `next` command. EACH RECORD is separately budgeted, so the budget is respected per record rather
    than breached by one giant one, and an omitted row is COUNTED rather than silently dropped. A
    view with no rows (a scalar payload like `explain` or `overview`) still emits its payload as a
    single item, so no view is answered with an empty stream.
    """

    from agent_workflows.renderers import AgentRenderer

    try:
        ctx = select_output(args)
    except ConflictingFlagsError as exc:
        print(f"error: {exc}")
        return EXIT_CANNOT_RUN

    rows: list[dict[str, Any]] = [dict(r) for r in result.rows]
    if not rows:
        # A scalar view still travels as one item, so `data` is never lost to the compact envelope.
        # Keep the `schema` view inside the per-record byte budget by streaming `attempt_grain` as
        # a second item record when present; `--json` and `run_query("schema")` stay a single dict.
        if (
            result.view == "schema"
            and isinstance(result.payload, Mapping)
            and "attempt_grain" in result.payload
        ):
            base_payload = {
                k: v for k, v in result.payload.items() if k != "attempt_grain"
            }
            rows = [
                {"payload": base_payload},
                {"payload": {"attempt_grain": result.payload["attempt_grain"]}},
            ]
        else:
            rows = [{"payload": dict(result.payload)}]
    else:
        # The scalar context (metric, grouping, versions) belongs with the rows, not in a record the
        # caller has to correlate, so it leads the stream as its own item.
        if result.payload:
            rows.insert(0, {"context": dict(result.payload)})

    if result.caveats:
        # A CAVEAT IS PART OF THE ANSWER. Missingness and the measured `model` coverage trap travel
        # in-band so an agent cannot read the numbers without also receiving what qualifies them.
        rows.append({"caveats": list(result.caveats)})

    # THE SUMMARY CARRIES THE QUERY'S COUNTS, NOT THE STREAM'S, and the distinction is load-bearing.
    # `render_stream` derives `omitted` from ITS OWN `--limit` truncation, which knows nothing about
    # the row bound the query engine already applied. Reporting that would tell a caller `omitted: 0`
    # for a page that left rows unread. So the items are rendered individually and the summary is
    # built from `result.total`/`result.emitted`/`result.omitted`, which are the real figures.
    renderer = AgentRenderer()
    parts = [renderer.render_item(row, "runs query", ctx) for row in rows]
    total = max(result.total, result.emitted)
    # THE SUMMARY IS RENDERED FROM THE ENGINE'S COUNTS AND ITS CALL IS KEPT AS SHIPPED.
    #
    # A `--fields` projection is now a no-op on this record, because `agent_schema._PRESERVED_FIELDS`
    # retains `total`/`emitted`/`omitted` and `next` (plan `64zok-fax76`, backlog `76xez-sib31`), and
    # `AgentRenderer.render_summary` retains `next` on a summary regardless.
    #
    # The call shape is justified by the counts reason given in the `THE SUMMARY CARRIES THE QUERY'S
    # COUNTS, NOT THE STREAM'S` block above, pointing to that block rather than repeating it.
    #
    # History: earlier versions of this call worked around a crash (`32mat-gad89`/`53fod-qub23`) and then a dropped `next` (`64zok-fax76`/`76xez-sib31`), both fixed.
    parts.append(
        renderer.render_summary(
            "runs query",
            total=total,
            emitted=result.emitted,
            omitted=max(0, total - result.emitted),
            outcome=result.outcome,
            exit_code=result.exit_code,
            next_cmd=result.next_command or None,
            complete=result.complete,
        )
    )
    text = "".join(parts)
    try:
        ctx.stdout.write(text)
        ctx.stdout.flush()
    except (BrokenPipeError, OSError):
        pass
    return result.exit_code


def _cannot_run(command: str, message: str, *, next_cmd: str = "") -> CommandResult:
    """The one shape for every refusal: exit 2, `cannot-run`, and an actionable remedy.

    `verified=False` / `complete=False` are REQUIRED by the schema's anti-greenwashing rules for a
    non-positive outcome, and stating them here means no caller has to remember to.
    """

    return CommandResult(
        command=command,
        status="cannot-run",
        exit_code=EXIT_CANNOT_RUN,
        summary=message,
        verified=False,
        complete=False,
        next_actions=[NextAction(next_cmd, "retry")] if next_cmd else [],
    )


# --------------------------------------------------------------------------------------------------
# E-03: analyze
# --------------------------------------------------------------------------------------------------
#
# FLAG PRECEDENCE, DOCUMENTED ONCE AND IMPLEMENTED IN THIS ORDER. The read-only reporting flags come
# FIRST, so a caller asking where the report is never triggers a sweep as a side effect:
#
#   1. --path   print the latest report path and exit. Reads nothing else, writes nothing.
#   2. --list   list published artifacts and the cache summary. Writes nothing.
#   3. --open   requires an existing report; it never implies an analysis.
#   4. the sweep (default), optionally --rebuild (ignore cache) and --keep-snapshot (publish one).
#
# --path and --list are mutually exclusive with each other and with --rebuild/--keep-snapshot,
# enforced by argparse groups in `cli.py` so the usage error is native and exits 2.


def _latest_report_path(repo: Path) -> Path:
    """The latest report's `index.html`, resolved THROUGH Order 07 (which resolves through Order 01).

    Order 07 publishes either a `latest` symlink into `versions/vNNNNNN/` or, on a platform where
    symlink creation is unprivileged-forbidden, the files directly in the report directory. Both
    layouts are checked here, in that order, because which one exists is a platform fact rather than
    a choice this module gets to make.
    """

    from agent_workflows import run_analytics_report as report_mod

    directory = report_mod.resolve_report_dir(repo)
    latest = directory / report_mod.LATEST_LINK_NAME / report_mod.INDEX_FILENAME
    if latest.exists():
        return latest
    return directory / report_mod.INDEX_FILENAME


def _analyze_path(args: argparse.Namespace) -> int:
    repo = _repo_root(args)
    path = _latest_report_path(repo)
    if not path.exists():
        return _emit(
            _cannot_run(
                "runs analyze",
                "no report has been published yet",
                next_cmd="aw runs analyze",
            ),
            args,
        )
    rel_path = _repo_rel(path, repo)
    result = CommandResult(
        command="runs analyze",
        status="clean",
        exit_code=EXIT_OK,
        summary=rel_path,
        evidence=[Evidence("report", rel_path, "measured")],
        data={"path": rel_path},
    )
    return _emit(result, args)


def _analyze_list(args: argparse.Namespace) -> int:
    from agent_workflows import run_analytics_report as report_mod
    from agent_workflows.runner_shared import analytics_snapshots_dir

    repo = _repo_root(args)
    directory = report_mod.resolve_report_dir(repo)
    snapshots_dir = analytics_snapshots_dir(repo)

    files: list[str] = []
    try:
        manifest = report_mod.read_manifest(
            directory / report_mod.LATEST_LINK_NAME
            if (directory / report_mod.LATEST_LINK_NAME).is_dir()
            else directory
        )
        files = sorted(str(name) for name in (manifest.get("files") or {}))
    except (report_mod.PublicationError, OSError):
        manifest = {}

    snapshots = (
        sorted(p.name for p in snapshots_dir.iterdir() if p.is_dir())
        if snapshots_dir.is_dir()
        else []
    )
    overview = query_mod.run_query("overview", repo=repo)

    result = CommandResult(
        command="runs analyze",
        status="clean",
        exit_code=EXIT_OK,
        summary=(
            f"{len(files)} report file(s), {len(snapshots)} snapshot(s), "
            f"{overview.payload.get('cached_runs', 0)} cached run(s)"
        ),
        evidence=[
            Evidence("report_files", len(files), "measured"),
            Evidence("snapshots", len(snapshots), "measured"),
            Evidence("cached_runs", overview.payload.get("cached_runs", 0), "measured"),
        ],
        data={
            "report_dir": _repo_rel(directory, repo),
            "files": files,
            "snapshots": snapshots,
            "cache": dict(overview.payload),
        },
    )
    return _emit(result, args)


def _analyze_open(args: argparse.Namespace) -> int:
    repo = _repo_root(args)
    path = _latest_report_path(repo)
    if not path.exists():
        return _emit(
            _cannot_run(
                "runs analyze",
                "no report to open; publish one first",
                next_cmd="aw runs analyze",
            ),
            args,
        )
    outcome = open_report(path)
    if not outcome.launched:
        return _emit(
            _cannot_run(
                "runs analyze",
                f"{outcome.detail}. {outcome.remedy}".strip(),
                next_cmd="aw runs analyze --path",
            ),
            args,
        )
    rel_path = _repo_rel(path, repo)
    result = CommandResult(
        command="runs analyze",
        status="clean",
        exit_code=EXIT_OK,
        summary=outcome.detail,
        evidence=[Evidence("report", rel_path, "measured")],
        data={"path": rel_path, "opened": True},
    )
    return _emit(result, args)


def _validate_extra_runs_dirs(
    raw_dirs: Sequence[str | Path], repo: Path
) -> tuple[list[Path], str | None]:
    """Validate explicit ``--runs-dir`` paths, failing closed on missing/non-dir/analytics paths."""
    from agent_workflows import run_viewer

    validated: list[Path] = []
    seen: set[Path] = set()
    for raw in raw_dirs:
        text = str(raw).strip()
        if not text:
            continue
        p = Path(text).expanduser()
        if not p.exists():
            return [], f"--runs-dir does not exist: {text}"
        if not p.is_dir():
            return [], f"--runs-dir is not a directory: {text}"
        if run_viewer._is_in_any_analytics_tree(p, repo):
            return [], f"--runs-dir points inside a reserved analytics tree: {text}"
        canon = p.resolve()
        if canon not in seen:
            seen.add(canon)
            validated.append(p)
    return validated, None


def _resolve_run_dirs(
    args: argparse.Namespace,
    repo: Path,
    *,
    extra_runs_dirs: Sequence[Path] = (),
) -> tuple[list[Path], list[str]]:
    """Resolve the requested targets to run directories, or ALL canonical + extra runs by default.

    Delegates to `run_viewer.resolve_target_runs_detailed`, which is the one resolver the viewer
    already uses, so `aw runs analyze <target>` selects exactly what `aw runs <target>` displays. It
    also excludes the reserved `analytics/` tree by construction, so analytics output can never be
    ingested as if it were a source run.
    """

    from agent_workflows import run_viewer

    targets = list(getattr(args, "targets", None) or [])
    return run_viewer.resolve_target_runs_detailed(
        targets, repo, extra_runs_dirs=extra_runs_dirs
    )


_RUN_STAMP_RE = re.compile(r"(\d{8})T(\d{6})")
_DATE_ONLY_RE = re.compile(r"^\s*(\d{4}-\d{2}-\d{2}|\d{8}|\d{4}/\d{2}/\d{2})\s*$")


class DateWindowError(ValueError):
    """A --since/--until value could not be parsed, or the window is empty by construction."""


def parse_date_window(
    since: str | None, until: str | None, *, now: Any = None
) -> tuple[Any, Any]:
    """Parse ``--since``/``--until`` into aware UTC datetimes ``(start, end)``; either may be None.

    ``start`` is INCLUSIVE and ``end`` EXCLUSIVE. A DATE-ONLY ``--until`` (``2026-10-01``) means "up
    to and including that whole day", so it is advanced by one day; a full timestamp is taken as is.
    Both accept what ``aw runs --since`` accepts (dates, timestamps, relative specs like ``30d``),
    because one parser owns the grammar (``run_viewer.parse_since_timestamp``).
    """

    import datetime as _dt

    from agent_workflows import run_viewer

    def _one(spec: str | None, *, end: bool) -> Any:
        if spec is None or not str(spec).strip():
            return None
        try:
            value = run_viewer.parse_since_timestamp(str(spec), now=now)
        except ValueError as exc:
            flag = "--until" if end else "--since"
            raise DateWindowError(f"{flag}: {exc}") from None
        if end and _DATE_ONLY_RE.match(str(spec)):
            value = value + _dt.timedelta(days=1)
        return value

    start = _one(since, end=False)
    stop = _one(until, end=True)
    if start is not None and stop is not None and stop <= start:
        raise DateWindowError(
            f"--until ({until}) is not after --since ({since}); the window would select nothing"
        )
    return start, stop


def run_started_at(run_dir: Path) -> Any:
    """When a run started, as an aware UTC datetime, or None when nothing records it.

    Reads ``state.json`` ``created_at`` first, then the ``YYYYMMDDTHHMMSS`` stamp every driver run
    directory name carries. Deliberately cheap: a date-filtered sweep must not pay for a full run
    summary per directory just to decide whether to skip it.
    """

    import datetime as _dt

    try:
        state = json.loads((Path(run_dir) / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    created = state.get("created_at") if isinstance(state, dict) else None
    if created:
        try:
            value = _dt.datetime.fromisoformat(str(created).replace("Z", "+00:00"))
            return value if value.tzinfo else value.replace(tzinfo=_dt.timezone.utc)
        except ValueError:
            pass
    m = _RUN_STAMP_RE.search(Path(run_dir).name)
    if m:
        try:
            return _dt.datetime.strptime(
                m.group(1) + m.group(2), "%Y%m%d%H%M%S"
            ).replace(tzinfo=_dt.timezone.utc)
        except ValueError:
            return None
    return None


def filter_runs_by_window(
    run_dirs: Sequence[Path], start: Any, end: Any
) -> tuple[list[Path], int]:
    """Keep the runs whose start falls in ``[start, end)``. Returns ``(kept, undated_dropped)``.

    A run with NO recorded start cannot be placed in a window, so when a window is set it is
    EXCLUDED and counted, never silently kept (it might be outside) or silently lost (the count is
    reported). With no window every run is kept.
    """

    if start is None and end is None:
        return list(run_dirs), 0
    kept: list[Path] = []
    undated = 0
    for run_dir in run_dirs:
        at = run_started_at(run_dir)
        if at is None:
            undated += 1
            continue
        if start is not None and at < start:
            continue
        if end is not None and at >= end:
            continue
        kept.append(run_dir)
    return kept, undated


def _window_label(start: Any, end: Any) -> dict[str, Any]:
    """The serializable description of a date window, or an empty dict when there is none."""

    import datetime as _dt

    if start is None and end is None:
        return {}
    out: dict[str, Any] = {}
    if start is not None:
        out["since"] = start.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if end is not None:
        out["until"] = end.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        out["until_semantics"] = "exclusive"
    return out


def _render_dashboard_html(
    repo: Path,
    run_dirs: Any,
    *,
    generated_label: str,
    window: dict[str, Any] | None = None,
) -> str:
    """runsdash (`15mod-gof35`): the drill-down dashboard over every analyzed run's session logs."""

    return _render_dashboard_and_facts(
        repo, run_dirs, generated_label=generated_label, window=window
    )[0]


def _render_dashboard_and_facts(
    repo: Path,
    run_dirs: Any,
    *,
    generated_label: str,
    window: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """The dashboard HTML and the session/attempt facts JSONL, from ONE pass over the session logs."""

    import datetime as _dt

    from agent_workflows import run_dashboard as dash_mod

    rows, info = dash_mod.collect_rows(list(run_dirs), repo=repo)
    info = dict(info)
    if window:
        # Shown in the dashboard header so a reader knows the page is a window, not the corpus.
        info["window"] = dict(window)
    payload = dash_mod.build_payload(
        rows,
        info,
        generated_label=generated_label,
        generated_at=_dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )
    return dash_mod.render_dashboard(payload), dash_mod.attempt_facts_jsonl(rows, info)


def _bundle_documents(
    repo: Path,
    run_dirs: Any,
    *,
    generated_label: str,
    window: dict[str, Any] | None = None,
    scoped: bool = False,
) -> dict[str, str]:
    """The bundle's documents: the dashboard as ``index.html`` and its ``attempts.jsonl`` facts.

    Both come from ONE pass over the session logs, so the page and ``aw runs query`` cannot
    disagree. A dashboard failure publishes a small ``index.html`` that names the failure rather
    than aborting a sweep whose cache update already succeeded. ``scoped`` is accepted for
    call-site compatibility; the dashboard is always built from exactly ``run_dirs``.
    """

    from agent_workflows import run_analytics_report as report_mod
    from agent_workflows import run_dashboard as dash_mod

    del scoped
    docs: dict[str, str] = {}
    try:
        index, facts = _render_dashboard_and_facts(
            repo, run_dirs, generated_label=generated_label, window=window
        )
        docs[dash_mod.ATTEMPT_FACTS_FILENAME] = facts
    except Exception as exc:
        from agent_workflows import run_analytics_html as html_mod

        index = (
            "<!doctype html><html><head><meta charset='utf-8'>"
            f"<title>Run analytics {report_mod.REPORT_SCHEMA_VERSION}</title></head>"
            "<body><h1>Run analytics</h1><p>The dashboard could not be rendered: "
            + html_mod.escape_text(f"{type(exc).__name__}: {exc}")
            + ". The machine-readable companion is analysis.json, and "
            "<code>aw runs query</code> answers from the cache.</p></body></html>"
        )
    docs[report_mod.INDEX_FILENAME] = index
    return docs


def _startup_timings_for_analyzed_runs(
    run_dirs: Sequence[Path],
    *,
    repo: Path,
) -> dict[str, Any]:
    """Summarize startup latency across ``run_dirs`` from cached facts (falling back to run files)."""
    from agent_workflows import run_analytics
    from agent_workflows import run_analytics_cache as cache_mod
    from agent_workflows import run_analytics_privacy as privacy_mod

    by_root_and_id: dict[tuple[str, str], dict[str, Any]] = {}
    by_run_id: dict[str, dict[str, Any]] = {}
    for entry in query_mod._cache_entries(repo):
        rid = str(entry.get("run_id") or "")
        srid = str(entry.get("source_root_id") or "")
        if rid:
            if srid:
                by_root_and_id[(srid, rid)] = entry
            by_run_id[rid] = entry

    salt: str | None = None
    salt_path = cache_mod.cache_root(repo) / "salt"
    if salt_path.is_file():
        try:
            salt = privacy_mod.load_or_create_salt(cache_mod.cache_root(repo))
        except Exception:
            salt = None

    records: list[Mapping[str, Any]] = []
    for run_dir in run_dirs:
        run_path = Path(run_dir)
        cached = None
        if salt is not None:
            srid = cache_mod.source_root_id(run_path.parent, salt=salt)
            cached = by_root_and_id.get((srid, run_path.name))
        if cached is None:
            cached = by_run_id.get(run_path.name)
        if cached is not None:
            records.append(cached)
            continue
        state: Mapping[str, Any] | None = None
        state_path = run_path / "state.json"
        if state_path.is_file():
            try:
                loaded = json.loads(state_path.read_text(encoding="utf-8"))
                if isinstance(loaded, Mapping):
                    state = loaded
            except (OSError, ValueError):
                state = None
        records.append(
            run_analytics.extract_startup_timings(state, run_path / "events.jsonl")
        )
    return run_analytics.summarize_startup_timings(records)


def _format_startup_evidence(summary: Mapping[str, Any]) -> str:
    metrics = summary.get("metrics") or {}
    parts: list[str] = []
    for key, label in (
        ("startup_to_first_output_seconds", "out"),
        ("startup_to_first_question_seconds", "q"),
        ("startup_to_first_execution_seconds", "exec"),
    ):
        stat = metrics.get(key)
        if isinstance(stat, Mapping) and stat.get("median") is not None:
            parts.append(f"{label}={float(stat['median']):.2f}s")
    n = int(summary.get("runs_with_startup_timings") or 0)
    if not parts:
        return f"n={n}"
    return f"{' '.join(parts)} (n={n})"


def _publish_snapshot(
    repo: Path,
    label: str,
    report: Any,
    run_dirs: Any = (),
    *,
    window: dict[str, Any] | None = None,
    scoped: bool = False,
    startup_timings: Mapping[str, Any] | None = None,
    run_coverage: Mapping[str, Any] | None = None,
) -> tuple[dict[str, Any], str]:
    """Publish an IMMUTABLE snapshot of this sweep. Returns ``(published, refusal_message)``.

    Delegates entirely to Order 07's :func:`run_analytics_report.publish_snapshot`, which owns the
    layout, the manifest-last completeness signal, and the refusal for a target outside the reserved
    analytics namespace. This function contributes only the CONTENT and the error translation, because
    a snapshot's shape is Order 07's contract and duplicating it here would create a second one.

    A REFUSAL IS RETURNED, NOT RAISED, so the caller reports it through the same record shape as every
    other failure and the sweep that already succeeded is not discarded by an exception.
    """

    from agent_workflows import run_analytics_report as report_mod

    documents = _bundle_documents(
        repo,
        run_dirs,
        generated_label=f"snapshot {label}",
        window=window,
        scoped=scoped,
    )
    analysis_payload = report.to_dict()
    if startup_timings is not None:
        analysis_payload["startup_timings"] = dict(startup_timings)
    if run_coverage is not None:
        for cov_key in ("runs_indexed", "runs_root", "coverage_status"):
            if cov_key in run_coverage:
                analysis_payload[cov_key] = run_coverage[cov_key]
        if run_coverage.get("incomplete_runs"):
            analysis_payload["incomplete_runs"] = list(run_coverage["incomplete_runs"])
    analysis = json.dumps(analysis_payload, indent=2, sort_keys=True) + "\n"
    try:
        published = report_mod.publish_snapshot(
            label,
            {
                **documents,
                "analysis.json": analysis,
            },
            repo=repo,
        )
    except report_mod.PublicationError as exc:
        return {}, f"the snapshot was refused: {exc}"
    except OSError as exc:
        return {}, f"the snapshot could not be written: {type(exc).__name__}"
    return (
        {
            "label": label,
            "directory": str(published.directory),
            "files": list(published.files),
        },
        "",
    )


def run_analyze(args: argparse.Namespace) -> int:
    """`aw runs analyze`: update the cache and publish the local report bundle.

    NEVER PROMPTS. This is a non-interactive verb on every path: there is no confirmation, no TTY
    check, and no question. A caller who wants a preview asks for `--path` or `--list`, both of which
    write nothing at all.
    """

    repo = _repo_root(args)

    # Precedence: read-only reporting flags first, so asking a question never causes a sweep.
    if getattr(args, "path", False):
        return _analyze_path(args)
    if getattr(args, "list", False):
        return _analyze_list(args)
    if getattr(args, "open", False) and not getattr(args, "rebuild", False):
        # `--open` alone opens what exists; combined with a sweep it opens the fresh output below.
        if _latest_report_path(repo).exists():
            return _analyze_open(args)

    extra_runs_dirs, runs_dir_err = _validate_extra_runs_dirs(
        list(getattr(args, "runs_dirs", None) or []), repo
    )
    if runs_dir_err:
        return _emit(
            _cannot_run(
                "runs analyze", runs_dir_err, next_cmd="aw runs analyze --help"
            ),
            args,
        )

    run_dirs, unresolved = _resolve_run_dirs(
        args, repo, extra_runs_dirs=extra_runs_dirs
    )
    if unresolved:
        from agent_workflows import run_viewer

        message = run_viewer.format_unresolvable_target_message(
            unresolved, repo_root=repo
        )
        return _emit(
            _cannot_run(
                "runs analyze", message.splitlines()[0], next_cmd="aw runs analyze"
            ),
            args,
        )

    try:
        win_start, win_end = parse_date_window(
            getattr(args, "since", None), getattr(args, "until", None)
        )
    except DateWindowError as exc:
        return _emit(
            _cannot_run("runs analyze", str(exc), next_cmd="aw runs analyze --help"),
            args,
        )
    window = _window_label(win_start, win_end)
    undated_excluded = 0
    if window:
        run_dirs, undated_excluded = filter_runs_by_window(run_dirs, win_start, win_end)
    # Whether the caller narrowed the corpus (a window or explicit targets); the dashboard is always
    # built from exactly the selected runs.
    scoped = bool(window) or bool(list(getattr(args, "targets", None) or []))

    try:
        ctx = select_output(args)
    except ConflictingFlagsError as exc:
        print(f"error: {exc}")
        return EXIT_CANNOT_RUN

    from agent_workflows import term as _term_mod
    from agent_workflows.result_types import OutputMode

    is_human = ctx.mode == OutputMode.HUMAN
    term = _term_mod.Term(color=ctx.color)
    is_tty = bool(getattr(ctx.stderr, "isatty", None) and ctx.stderr.isatty())

    total_runs = len(run_dirs)
    if is_human and total_runs > 0:
        term.step_cue(f"Analyzing {total_runs} run(s)...", stream=ctx.stderr)

    def _progress(idx: int, total: int, run_id: str) -> None:
        if not is_human:
            return
        if is_tty:
            msg = f"Analyzing run {idx}/{total}: {run_id[:36]}..."
            ctx.stderr.write(f"\r{term.severity_label('info')} {msg}")
            ctx.stderr.flush()
        elif idx % 50 == 0 or idx == total:
            term.step_cue(f"Analyzing runs ({idx}/{total})...", stream=ctx.stderr)

    from agent_workflows import artifact_meta
    from agent_workflows import run_analytics
    from agent_workflows import run_analytics_cache as cache_mod
    from agent_workflows import runner_shared

    meta_ctx = artifact_meta.legacy_context(repo)
    records_root = Path(meta_ctx.logical_roots["records"])
    state_root = Path(meta_ctx.logical_roots["state"])
    canonical_runs_root = runner_shared.state_root(repo).resolve()

    conn = artifact_meta.open_cache(records_root, state_root)
    try:
        refresh_res = artifact_meta.refresh_run_index(
            conn,
            repo,
            force=bool(getattr(args, "rebuild", False)),
        )
        indexed_ids = set(artifact_meta.list_indexed_run_ids(conn))
        incomplete_ids = {inc.run_id for inc in refresh_res.incomplete_runs}
        coverage = artifact_meta.read_run_coverage(
            conn,
            repo,
            incomplete_runs=refresh_res.incomplete_runs,
        )

        def _build_facts(
            run_dir: Path | str,
        ) -> tuple[dict[str, Any], list[dict[str, Any]], list[str], list[str]]:
            base = Path(run_dir)
            try:
                resolved_parent = base.parent.expanduser().resolve()
            except OSError:
                resolved_parent = base.parent
            if (
                resolved_parent == canonical_runs_root
                and base.name in indexed_ids
                and base.name not in incomplete_ids
            ):
                return run_analytics.build_cache_facts_from_index(
                    conn,
                    base.name,
                    run_dir=base,
                )
            return run_analytics.build_cache_facts(base)

        try:
            if getattr(args, "rebuild", False):
                _clear_cache(repo)
            report = cache_mod.update_cache(
                run_dirs,
                build_facts=_build_facts,
                repo=repo,
                progress=_progress,
            )
        except cache_mod.CacheError as exc:
            return _emit(
                _cannot_run(
                    "runs analyze",
                    f"the analytics cache refused the update: {exc}",
                    next_cmd="aw runs analyze --rebuild",
                ),
                args,
            )
    finally:
        conn.close()

    try:
        canonical_runs_root.relative_to(repo.resolve())
        runs_root_display = _repo_rel(canonical_runs_root, repo)
    except ValueError:
        runs_root_display = coverage.runs_root
    incomplete_runs_payload = [inc.to_dict() for inc in coverage.incomplete_runs]
    coverage_payload: dict[str, Any] = {
        "runs_indexed": coverage.runs_indexed,
        "runs_root": runs_root_display,
        "coverage_status": coverage.coverage_status,
    }
    if incomplete_runs_payload:
        coverage_payload["incomplete_runs"] = incomplete_runs_payload

    if is_human and total_runs > 0:
        if is_tty:
            ctx.stderr.write(
                f"\r\033[2K{term.severity_label('info')} Analyzed {total_runs} run(s).\n"
            )
            ctx.stderr.flush()
        else:
            term.step_cue(f"Analyzed {total_runs} run(s).", stream=ctx.stderr)

    totals = report.totals
    skipped = totals.get("skip", 0)
    # A SKIPPED RUN IS A FINDING, NOT A SILENT SUCCESS. `update_cache` isolates one run's failure so
    # the sweep completes, which is correct; reporting exit 0 for a sweep that could not read part of
    # its corpus would hide exactly what that isolation preserved.
    status = "findings" if skipped else "clean"
    exit_code = EXIT_FINDINGS if skipped else EXIT_OK
    summary = (
        f"analyzed {totals.get('total', 0)} run(s): {totals.get('hit', 0)} cached, "
        f"{totals.get('rebuild', 0)} rebuilt, {skipped} skipped"
    )
    if window:
        summary += " in window {0} .. {1}".format(
            window.get("since", "start"), window.get("until", "now")
        )
        if undated_excluded:
            summary += f" ({undated_excluded} undated run(s) excluded)"

    startup_summary = _startup_timings_for_analyzed_runs(run_dirs, repo=repo)
    analysis_payload = report.to_dict()
    analysis_payload["startup_timings"] = startup_summary
    analysis_payload.update(coverage_payload)

    if is_human:
        term.step_cue("Publishing report bundle...", stream=ctx.stderr)

    # PUBLISH THE LATEST REPORT, WHICH IS WHAT THIS VERB DOCUMENTS ITSELF AS DOING. Its own help says
    # it "updates the analytics cache and publishes the local report", `--path` is documented as
    # printing "the latest report's path", and Order 07's goal was to "generate the latest report
    # directly at <resolved-runs-root>/analytics/index.html". None of that happened: publication was
    # reachable ONLY through `--keep-snapshot`, so a plain sweep left `report_files: 0` and `--path`
    # exited 2 cannot-run on its own happy path. Measured 2026-09-18 after analyzing 180 runs.
    # ADVISORY, NEVER FATAL: a completed sweep is the valuable part, so a publication failure is
    # reported in the record rather than discarding the cache update that already succeeded.
    report_published: dict[str, Any] = {}
    report_refusal = ""
    try:
        from agent_workflows import run_analytics_report as report_mod

        published = report_mod.publish_bundle(
            report_mod.resolve_report_dir(repo),
            {
                **_bundle_documents(
                    repo,
                    run_dirs,
                    generated_label="latest",
                    window=window,
                    scoped=scoped,
                ),
                "analysis.json": json.dumps(analysis_payload, indent=2, sort_keys=True)
                + "\n",
            },
            generated_label="latest",
            repo=repo,
        )
        report_published = {
            "directory": str(published.directory),
            "files": list(published.files),
        }
    except (
        Exception
    ) as exc:  # pragma: no cover - defensive; never kill a completed sweep
        report_refusal = f"{type(exc).__name__}: {exc}"

    if is_human:
        if report_refusal:
            term.step_cue(
                f"Report publication failed: {report_refusal}", stream=ctx.stderr
            )
        else:
            term.step_cue("Report published.", stream=ctx.stderr)

    snapshot_label = getattr(args, "keep_snapshot", None)
    snapshot: dict[str, Any] = {}
    if snapshot_label:
        published, refusal = _publish_snapshot(
            repo,
            str(snapshot_label),
            report,
            run_dirs,
            window=window,
            scoped=scoped,
            startup_timings=startup_summary,
            run_coverage=coverage_payload,
        )
        if refusal:
            return _emit(
                _cannot_run(
                    "runs analyze",
                    refusal,
                    next_cmd="aw runs analyze --list",
                ),
                args,
            )
        snapshot = published

    latest_html = _latest_report_path(repo)
    report_rel = _repo_rel(latest_html, repo) if latest_html.exists() else None
    analysis_file = latest_html.parent / "analysis.json"
    analysis_rel = _repo_rel(analysis_file, repo) if analysis_file.exists() else None

    data: dict[str, Any] = {
        "totals": dict(totals),
        "findings": skipped,
        "startup_timings": startup_summary,
        **coverage_payload,
    }
    if extra_runs_dirs:
        data["extra_runs_dirs"] = len(extra_runs_dirs)
    if window:
        data["window"] = dict(
            window, runs=len(run_dirs), undated_excluded=undated_excluded
        )
    if snapshot:
        data["snapshot"] = snapshot
    if report_published:
        data["report"] = dict(report_published)
        if report_rel:
            data["report"]["index_html"] = report_rel
        if analysis_rel:
            data["report"]["analysis_json"] = analysis_rel
    if report_refusal:
        # Named, not swallowed: a sweep that could not publish must say so, or the operator reads a
        # clean record and a stale report as agreement.
        data["report_refusal"] = report_refusal

    evidence = [
        Evidence("runs", totals.get("total", 0), "measured"),
        Evidence("cache_hits", totals.get("hit", 0), "measured"),
        Evidence("skipped", skipped, "measured" if skipped else "verified"),
    ]
    if extra_runs_dirs:
        evidence.append(Evidence("extra_runs_dirs", len(extra_runs_dirs), "measured"))
    if startup_summary.get("runs_with_startup_timings", 0) > 0:
        evidence.append(
            Evidence(
                "startup_median_s",
                _format_startup_evidence(startup_summary),
                "measured",
            )
        )
    if report_published and report_rel:
        evidence.append(Evidence("report", report_rel, "verified"))
    if report_published and analysis_rel:
        evidence.append(Evidence("analysis", analysis_rel, "verified"))
    if snapshot:
        from agent_workflows import run_analytics_report as report_mod

        snapshot_dir = Path(snapshot.get("directory", ""))
        snapshot_html = snapshot_dir / report_mod.INDEX_FILENAME
        if snapshot_html.exists():
            evidence.append(
                Evidence("snapshot", _repo_rel(snapshot_html, repo), "verified")
            )
    if report_refusal:
        evidence.append(Evidence("report_refusal", report_refusal, "measured"))
    if window:
        evidence.append(
            Evidence(
                "window",
                "{0}..{1}".format(window.get("since", ""), window.get("until", "")),
                "measured",
            )
        )
        if undated_excluded:
            evidence.append(Evidence("undated_excluded", undated_excluded, "measured"))

    next_actions = [NextAction("aw runs query overview", "inspect")]
    if report_rel and not report_refusal:
        next_actions.append(
            NextAction("aw runs analyze --open", "open report in browser")
        )

    result = CommandResult(
        command="runs analyze",
        status=status,
        exit_code=exit_code,
        summary=(
            summary
            + (f", snapshot {snapshot_label}" if snapshot else "")
            + (" (report NOT published)" if report_refusal else "")
        ),
        applied=True,
        evidence=evidence,
        data=data,
        next_actions=next_actions,
    )
    rc = _emit(result, args)

    if getattr(args, "open", False):
        path = _latest_report_path(repo)
        if path.exists():
            open_report(path)
    return rc


def _clear_cache(repo: Path) -> None:
    """Discard cache ENTRIES so the next sweep rebuilds them. Never touches a source run.

    Deletes only entry directories under Order 02's own `cache_root`, and only after confirming that
    root is inside the reserved analytics namespace. The containment check is belt-and-braces: the
    resolver already returns a path inside it, and a recursive delete is the one operation where
    trusting that is not good enough.
    """

    import shutil

    from agent_workflows import run_analytics_cache as cache_mod
    from agent_workflows.runner_shared import path_is_within_analytics

    root = cache_mod.cache_root(repo)
    if not root.is_dir() or not path_is_within_analytics(root, repo):
        return
    for child in sorted(root.iterdir()):
        if child.is_dir():
            shutil.rmtree(child)
    # runsdash (`15mod-gof35`): the dashboard's per-session stats cache is disposable too, so a rebuild
    # re-parses every session log rather than trusting a (size, mtime) stamp.
    from agent_workflows import run_dashboard as dash_mod

    stats = root / dash_mod.STATS_CACHE_FILENAME
    if stats.is_file():
        stats.unlink()


# --------------------------------------------------------------------------------------------------
# E-06: query
# --------------------------------------------------------------------------------------------------


def run_query_leaf(args: argparse.Namespace) -> int:
    """`aw runs query <view>`: emit one bounded view through the existing `aw.agent/v1` envelope.

    THE PAYLOAD RIDES IN `data`; THE ENVELOPE IS UNCHANGED. No new schema version, no added
    `RECORD_KINDS` member, no added `VALID_OUTCOMES` value, and the enforced 1200-byte / 400-token
    budget is respected by BOUNDING the view rather than by raising the budget. A refused slice maps
    to the existing `cannot-run`, which is the closest shipped outcome.
    """

    view = getattr(args, "view", None)
    if not view:
        return _emit(
            _cannot_run(
                "runs query",
                f"name a view: {', '.join(query_mod.VIEWS)}",
                next_cmd="aw runs query schema",
            ),
            args,
        )

    try:
        result = query_mod.run_query(
            view,
            repo=_repo_root(args),
            filters=getattr(args, "filter", None),
            group_by=getattr(args, "group_by", None),
            metric=getattr(args, "metric", None),
            stat=getattr(args, "stat", None),
            limit=getattr(args, "limit", None),
            analysis=getattr(args, "analysis", None),
            finding_id=getattr(args, "finding", None),
            severity=getattr(args, "severity", None),
            taxonomy=getattr(args, "taxonomy", None),
            price=getattr(args, "price", None),
        )
    except query_mod.QueryError as exc:
        return _emit(
            _cannot_run("runs query", str(exc), next_cmd="aw runs query schema"),
            args,
        )

    if result.refused:
        # A FORWARDED REFUSAL, NOT AN ERROR OF OURS. The verdict, the observed n and the reason are
        # Order 06's, reproduced verbatim so a caller can tell a measured power judgement from a
        # query that went wrong.
        #
        # THE VERDICT MUST SURVIVE INTO THE MACHINE RECORD. The compact envelope omits `data`, so a
        # plain `CommandResult` here would emit `outcome: cannot-run` and DROP the verdict, the
        # observed n and the reason, leaving an agent unable to distinguish "the corpus cannot support
        # this analysis at n=3" from "your query was malformed". Both are exit 2, and conflating them
        # is precisely the failure this view exists to prevent. So the refusal fields are lifted onto
        # the record itself.
        try:
            ctx = select_output(args)
        except ConflictingFlagsError as exc:
            print(f"error: {exc}")
            return EXIT_CANNOT_RUN
        if ctx.is_agent:
            from agent_workflows import agent_schema

            record: dict[str, Any] = {
                "schema": agent_schema.SCHEMA_VERSION,
                "kind": "error",
                "cmd": "runs query",
                "outcome": "cannot-run",
                "exit": EXIT_CANNOT_RUN,
                "verified": False,
                "complete": False,
                "findings": 0,
                "view": result.view,
                "refused": True,
                "verdict": result.verdict,
                "reason": result.reason,
                "sample_size": result.sample_size,
                "caveats": list(result.caveats),
                "next": None,
            }
            if ctx.fields:
                record = agent_schema.filter_record_fields(record, ctx.fields)
            text = agent_schema.render_jsonl_record(record)
            try:
                ctx.stdout.write(text)
                ctx.stdout.flush()
            except (BrokenPipeError, OSError):
                pass
            return EXIT_CANNOT_RUN

        refusal = CommandResult(
            command="runs query",
            status="cannot-run",
            exit_code=EXIT_CANNOT_RUN,
            summary=f"{result.verdict}: {result.reason}",
            verified=False,
            complete=False,
            evidence=[Evidence("sample_size", result.sample_size, "measured")],
            data=result.to_dict(),
        )
        return _emit(refusal, args)

    # In AGENT mode the payload travels as an item stream (see `_emit_query_agent`); the compact
    # single-record envelope would drop `data`, which for a query is the answer itself.
    try:
        agent_ctx = select_output(args)
    except ConflictingFlagsError as exc:
        print(f"error: {exc}")
        return EXIT_CANNOT_RUN
    if agent_ctx.is_agent:
        return _emit_query_agent(result, args)

    status = "partial" if not result.complete else "clean"
    next_actions = (
        [NextAction(result.next_command, "page")] if result.next_command else []
    )

    if result.view == "overview":
        p = result.payload or {}
        cached = p.get("cached_runs", 0)
        complete = p.get("complete_runs", 0)
        incomplete = p.get("incomplete_runs", 0)
        unreadable = p.get("unreadable_entries", 0)
        flags = p.get("quality_flag_counts") or {}
        flags_val: Any = (
            ", ".join(f"{k} ({v})" for k, v in flags.items()) if flags else 0
        )
        req_analyses = p.get("required_analyses", 0)
        ref_analyses = p.get("refused_analyses", 0)
        summary = (
            f"{cached} cached run(s): {complete} complete, {incomplete} incomplete"
            if cached
            else "0 cached runs; run 'aw runs analyze' to populate cache"
        )
        evidence = [
            Evidence("cached_runs", cached, "measured"),
            Evidence("complete_runs", complete, "measured"),
            Evidence(
                "incomplete_runs",
                incomplete,
                "verified" if incomplete == 0 else "measured",
            ),
            Evidence(
                "unreadable_entries",
                unreadable,
                "verified" if unreadable == 0 else "measured",
            ),
            Evidence(
                "quality_flags",
                flags_val,
                "measured" if flags else "verified",
            ),
            Evidence("required_analyses", req_analyses, "measured"),
            Evidence(
                "refused_analyses",
                ref_analyses,
                "verified" if ref_analyses == 0 else "measured",
            ),
        ]
        if result.caveats:
            detail = (
                result.caveats[0]
                if len(result.caveats) == 1
                else f"{len(result.caveats)} caveat(s)"
            )
            evidence.append(
                Evidence("caveats", len(result.caveats), "measured", detail=detail)
            )
        next_actions = (
            [
                NextAction("aw runs query data-quality", "inspect data quality"),
                NextAction("aw runs analyze", "update cache"),
            ]
            if cached
            else [NextAction("aw runs analyze", "populate cache")]
        )
    elif result.view == "schema":
        p = result.payload or {}
        views = p.get("views", [])
        metrics = p.get("metrics", [])
        summary = f"schema: {len(views)} views, {len(metrics)} metrics"
        evidence = [
            Evidence("views", len(views), "measured"),
            Evidence("metrics", len(metrics), "measured"),
            Evidence("stats", len(p.get("stats", [])), "measured"),
            Evidence("filter_fields", len(p.get("filter_fields", [])), "measured"),
            Evidence("group_by_fields", len(p.get("group_by_fields", [])), "measured"),
        ]
        next_actions = [NextAction("aw runs query overview", "inspect corpus overview")]
    else:
        summary = (
            f"{result.view}: {result.emitted} of {result.total} row(s)"
            if result.rows or result.total
            else f"{result.view}"
        )
        evidence = [Evidence("emitted", result.emitted, "measured")]
        if result.caveats:
            evidence.append(
                Evidence(
                    "caveats",
                    len(result.caveats),
                    "measured",
                    detail=result.caveats[0]
                    if len(result.caveats) == 1
                    else f"{len(result.caveats)} caveat(s)",
                )
            )

    payload = CommandResult(
        command="runs query",
        status=status,
        exit_code=result.exit_code,
        summary=summary,
        complete=result.complete,
        evidence=evidence,
        data=result.to_dict(),
        next_actions=next_actions,
        target=result.view,
    )
    return _emit(payload, args)


# --------------------------------------------------------------------------------------------------
# runanalytics Order 09 (`75yig-dek22`) E-01: export
# --------------------------------------------------------------------------------------------------
#
# FLAG PRECEDENCE, AND THE DEFAULT IS THE SAFE ONE. Without `--apply` this verb PREVIEWS: it reports
# exactly what would be written and writes nothing at all. That is the `dry_run_default` gate its
# `CommandDeclaration` carries, and it is the honest posture for a command whose output a human may
# hand to someone else.
#
#   1. resolve the tier (default `metrics`); an unknown tier is REFUSED, never narrowed.
#   2. for `raw`, require BOTH an explicit `--include` selection and the `--by-human` attestation.
#      Either alone is insufficient: a selection without consent is an unreviewed disclosure, and
#      consent without a selection has nothing to disclose (`select_raw_files` returns [] by design).
#   3. build the payload and the preview.
#   4. write ONLY under `--apply`, and only inside the reserved analytics namespace.


def _export_destination(repo: Path, args: argparse.Namespace, tier: str) -> Path:
    """Where a bundle lands. Inside the reserved namespace unless the caller names a path.

    Resolved through Order 01's `analytics_exports_dir` rather than by composing the runs literal.
    An explicit `--out` is honored as given, because an operator exporting to a scratch directory
    they will inspect and delete is the expected workflow and forcing it under `.aw/` would make the
    bundle harder to find, not safer.
    """

    from agent_workflows.runner_shared import analytics_exports_dir

    explicit = getattr(args, "out", None)
    if explicit:
        return Path(str(explicit))
    from datetime import datetime, timezone

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return analytics_exports_dir(repo) / f"{stamp}-{tier}"


def _common_base(run_dirs: Sequence[Path]) -> Path | None:
    """The common parent of the selected run directories, used to keep raw paths distinct.

    Returns None when there is nothing to base (no runs), which is safe because there are then no
    files either. With one or more runs this is their shared parent, so a copied file keeps its
    `<run-id>/<relative path>` shape instead of collapsing onto a same-named sibling.
    """

    resolved = [Path(d).resolve() for d in run_dirs]
    if not resolved:
        return None
    try:
        return Path(os.path.commonpath([str(p) for p in resolved]))
    except ValueError:  # pragma: no cover - only on mixed drives/relative mixes
        return resolved[0].parent


def run_export_leaf(args: argparse.Namespace) -> int:
    """`aw runs export`: build an inspectable, sensitivity-tiered bundle. Previews by default."""

    from agent_workflows import run_analytics_export as export_mod
    from agent_workflows import run_analytics_submit as submit_mod

    repo = _repo_root(args)
    tier = str(getattr(args, "tier", None) or export_mod.DEFAULT_TIER)
    apply_it = bool(getattr(args, "apply", False))
    include = list(getattr(args, "include", None) or [])
    by_human = bool(getattr(args, "by_human", False))
    actor = str(getattr(args, "actor", None) or "")

    try:
        # An unknown tier is refused here rather than defaulted, so a typo cannot silently produce a
        # bundle at a sensitivity the caller did not ask for.
        export_mod.tier_claims_safety(tier)
    except export_mod.ExportRefusal as exc:
        return _emit(
            _cannot_run("runs export", str(exc), next_cmd="aw runs export --help"), args
        )

    destination = _export_destination(repo, args, tier)

    # THE RAW TIER'S TWO PRECONDITIONS. Reported as a REFUSAL (exit 1) rather than a usage error,
    # because the invocation is well-formed and the answer is "not without consent".
    #
    # THE DECISION USES THE SHARED PREDICATE; THE MESSAGE DOES NOT. `attestation_refusal` is the one
    # consent predicate for this Set and is deliberately reused here rather than reimplemented, but
    # its refusal TEXT runs the destination through `_redact_url`, which is right for a submission
    # endpoint and useless for a local directory: measured, it rendered a filesystem path as the
    # literal `<url>`. So the reason is authored here, naming the tier and the real destination.
    attestation: submit_mod.Attestation | None = None
    if tier == export_mod.RAW_TIER:
        if by_human:
            attestation = submit_mod.Attestation(
                tier=tier,
                destination=str(destination),
                by_human=True,
                actor=actor or "unnamed actor",
            )
        if (
            submit_mod.attestation_refusal(
                attestation, tier=tier, destination=str(destination)
            )
            is not None
        ):
            return _emit(
                CommandResult(
                    command="runs export",
                    status="fail",
                    exit_code=EXIT_FINDINGS,
                    summary=(
                        f"refusing a {tier} export to {destination}: it copies ORIGINAL run "
                        "artifacts (prompts, conversations, code, commands, paths, possibly "
                        "secrets) and requires an explicit --by-human attestation; --yes alone "
                        "does NOT authorize it"
                    ),
                    verified=False,
                    complete=False,
                    applied=False,
                    data={
                        "tier": tier,
                        "destination": str(destination),
                        "code": "not-attested",
                        "remedy": (
                            "re-run with --by-human --actor '<who attested>'; --yes does not "
                            "authorize a raw export"
                        ),
                        "wrote_anything": False,
                    },
                    next_actions=[
                        NextAction(
                            "aw runs export --tier raw --include prompt --by-human "
                            "--actor '<who>' --apply",
                            "attest",
                        )
                    ],
                ),
                args,
            )
        if not include:
            return _emit(
                CommandResult(
                    command="runs export",
                    status="fail",
                    exit_code=EXIT_FINDINGS,
                    summary=(
                        "refusing a raw export with no --include selection: the raw tier selects "
                        "NOTHING by default, so this would produce an empty bundle"
                    ),
                    verified=False,
                    complete=False,
                    applied=False,
                    data={
                        "tier": tier,
                        "code": "no-selection",
                        "remedy": "name what to include, e.g. --include prompt --include session",
                        "wrote_anything": False,
                    },
                ),
                args,
            )

    # THE ENVELOPES COME FROM ORDER 02'S CACHE, ALREADY PROJECTED. This module reads them through
    # Order 02's own loader and applies no filter of its own.
    from agent_workflows import run_analytics_cache as cache_mod

    envelopes: list[Any] = []
    unreadable = 0
    cache_root = cache_mod.cache_root(repo)
    if cache_root.is_dir():
        for entry_path in sorted(cache_root.rglob(cache_mod.ENTRY_FILENAME)):
            try:
                envelopes.append(cache_mod.load_entry(entry_path))
            except (cache_mod.CacheError, OSError, ValueError):
                unreadable += 1

    payload: dict[str, Any]
    sanitizer_report: dict[str, Any] | None = None
    raw_files: list[Path] = []
    raw_base: Path | None = None
    if tier == export_mod.DEFAULT_TIER:
        payload = export_mod.build_metrics_payload(envelopes)
    elif tier == "events-redacted":
        payload = export_mod.build_redacted_events(envelopes)
        # THE DETECTOR RUNS AS CORROBORATION AND SHIPS ITS OWN BLIND SPOTS. It is not the boundary;
        # the field allowlist above is. See the export module's docstring for the measurement.
        sanitizer_report = export_mod.sanitizer_blind_spot_report(
            [json.dumps(payload, sort_keys=True)], repo_root=repo
        )
    else:
        run_dirs, _unresolved = _resolve_run_dirs(args, repo)
        raw_files = export_mod.select_raw_files(run_dirs, include=include)
        # A BASE IS REQUIRED, NOT OPTIONAL, AND OMITTING IT SILENTLY LOSES FILES. `write_bundle`
        # falls back to `src.name` when `raw_base` is None, and EVERY run directory contains a
        # `prompt.md`, so a two-run raw export produced ONE `raw/prompt.md` and dropped the other
        # (measured while wiring this leaf). The base is the common parent of the selected runs, so
        # each file keeps its `<run-id>/...` path and collisions are impossible by construction.
        raw_base = _common_base(run_dirs)
        payload = {
            "tier": export_mod.RAW_TIER,
            "schema_version": export_mod.EXPORT_SCHEMA_VERSION,
            "selected_file_count": len(raw_files),
            "claims_anonymity": False,
            "residual_risk": list(export_mod.residual_risk_notes(export_mod.RAW_TIER)),
        }

    preview = export_mod.preview_raw_selection(raw_files, tier=tier, base=raw_base)

    evidence = [
        Evidence("tier", tier, "measured"),
        Evidence("cached_runs", len(envelopes), "measured"),
        Evidence(
            "selected_files",
            preview.file_count,
            "measured" if raw_files else "verified",
        ),
    ]
    if unreadable:
        evidence.append(Evidence("unreadable_cache_entries", unreadable, "measured"))

    data: dict[str, Any] = {
        "tier": tier,
        "destination": str(destination),
        "preview": preview.to_dict(),
        "claims_anonymity": False,
        "residual_risk": list(export_mod.residual_risk_notes(tier)),
        "unreadable_cache_entries": unreadable,
    }
    if sanitizer_report is not None:
        # The blind-spot enumeration travels with the answer, so a caller reading the record cannot
        # see "0 findings" without also seeing what was never looked for.
        data["sanitizer_report"] = sanitizer_report

    if not apply_it:
        data["wrote_anything"] = False
        return _emit(
            CommandResult(
                command="runs export",
                status="preview",
                exit_code=EXIT_OK,
                summary=(
                    f"preview only: a {tier} bundle of {preview.file_count} selected file(s) "
                    f"would be written to {destination}; nothing was written"
                ),
                applied=False,
                evidence=evidence,
                data=data,
                next_actions=[NextAction("aw runs export --apply", "write")],
                target=tier,
            ),
            args,
        )

    try:
        bundle = export_mod.write_bundle(
            destination,
            tier=tier,
            payload=payload,
            raw_files=raw_files,
            raw_base=raw_base,
            sanitizer_report=sanitizer_report,
        )
    except (export_mod.ExportRefusal, OSError) as exc:
        return _emit(
            _cannot_run(
                "runs export",
                f"the bundle could not be written: {exc}",
                next_cmd="aw runs export",
            ),
            args,
        )

    data["wrote_anything"] = True
    data["manifest_path"] = str(bundle.manifest_path)
    data["file_count"] = len(bundle.entries)
    if attestation is not None:
        # E-08 requires the attestation be "recorded with provenance", so the record says WHO
        # authorized this disclosure rather than only that someone did.
        data["attestation"] = attestation.to_dict()
    return _emit(
        CommandResult(
            command="runs export",
            status="clean",
            exit_code=EXIT_OK,
            summary=(
                f"wrote a {tier} bundle of {len(bundle.entries)} file(s) to {bundle.root} "
                f"(MINIMIZED, not anonymous)"
            ),
            applied=True,
            evidence=evidence,
            data=data,
            next_actions=[NextAction(f"aw runs submit {bundle.root}", "submit")],
            target=tier,
        ),
        args,
    )


# --------------------------------------------------------------------------------------------------
# runanalytics Order 09 (`75yig-dek22`) E-01: submit
# --------------------------------------------------------------------------------------------------
#
# THE EXPECTED OUTCOME IS `unavailable`, AND THAT IS THE DELIVERABLE RATHER THAN A STUB. No endpoint,
# operator, TLS posture, retention policy, access policy, deletion method or contact for analytics
# submission is approved anywhere in this repository, so `submit_bundle` returns an actionable
# `unavailable` and transmits nothing. Every validation, transport and consent decision belongs to
# `run_analytics_submit`; this function reads the configuration, calls it, and renders the result.


def run_submit_leaf(args: argparse.Namespace) -> int:
    """`aw runs submit <bundle>`: submit a validated bundle, or refuse with a reason."""

    from agent_workflows import run_analytics_submit as submit_mod
    from agent_workflows import run_analytics_wizard as wizard_mod

    repo = _repo_root(args)
    bundle = getattr(args, "bundle", None)
    if not bundle:
        return _emit(
            _cannot_run(
                "runs submit",
                "name the exported bundle DIRECTORY to submit (the one holding manifest.json)",
                next_cmd="aw runs export --apply",
            ),
            args,
        )
    root = Path(str(bundle))
    if not root.is_dir():
        return _emit(
            _cannot_run(
                "runs submit",
                f"no bundle directory at {root}",
                next_cmd="aw runs export --apply",
            ),
            args,
        )

    # THE ENDPOINT IS READ FROM THE GITIGNORED MACHINE-LOCAL BINDING, never from the XDG user config,
    # which measurably DROPS an unregistered key on save (E-09). The credential itself is never
    # stored: what is configured is the NAME of an environment variable.
    settings = wizard_mod.read_settings(repo)
    endpoint = settings.endpoint()
    destination = str(endpoint.get("url") or "")

    tier = getattr(args, "tier", None)
    attestation = (
        submit_mod.Attestation(
            tier=str(tier or ""),
            destination=destination,
            by_human=True,
            actor=str(getattr(args, "actor", None) or "") or "unnamed actor",
        )
        if bool(getattr(args, "by_human", False))
        else None
    )

    result = submit_mod.submit_bundle(
        root,
        endpoint=endpoint,
        tier=str(tier) if tier else None,
        attestation=attestation,
    )

    status_map = {
        submit_mod.STATUS_SUBMITTED: "clean",
        submit_mod.STATUS_UNAVAILABLE: "fail",
        submit_mod.STATUS_REFUSED: "fail",
    }
    transmitted = bool(result.get("transmitted"))
    exit_code = int(result.get("exit_code", EXIT_FINDINGS))
    return _emit(
        CommandResult(
            command="runs submit",
            status=status_map.get(str(result.get("status")), "fail"),
            exit_code=exit_code,
            summary=str(result.get("summary") or ""),
            verified=transmitted,
            complete=transmitted,
            applied=transmitted,
            evidence=[
                Evidence("transmitted", transmitted, "verified"),
                Evidence("status", str(result.get("status")), "measured"),
            ],
            data={
                "status": result.get("status"),
                "code": result.get("code"),
                "remedy": result.get("remedy"),
                # The receipt carries no credential by construction (`auth_value_recorded` is False
                # and the destination is reduced to scheme+host), so it is safe to surface.
                "receipt": result.get("receipt"),
                "transmitted": transmitted,
            },
            next_actions=(
                []
                if transmitted
                else [NextAction("aw runs export --apply", "export locally")]
            ),
            target=str(root),
        ),
        args,
    )

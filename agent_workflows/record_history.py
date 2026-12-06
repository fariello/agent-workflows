"""Read side of the retired global workflow-history sidecar (spec 20260818-62gab-muh89-02, Section 3).

The sidecar was ONE file per repo, `.aw/records/history.jsonl`, keyed by id6, each line a JSON object
`{id6, date, tree, workflow, actor, message}`; rename/regroup records added `verb`, `from_name`,
`to_name` and `key_kind` (the rename ledger of IPD 66her-rov12). The metadata cutover (spec `45xew-rij49` 5.2
step 2, plan `37fac-dib97`) retired every writer: `append`, `append_advisory`, `append_rename` and
`record_rename`. Status and history now live in each record's own `meta/<id6>.jsonl` log, and a
`rename` event (4.2 PATH HISTORY) replaces the rename ledger. Migration step 2 imports each sidecar
record as a `legacy` event and moves the file into the gitignored export.

What remains: `history_path`/`SIDECAR_RELPATH` (the migration and lane containment locate a
leftover file with them), `read_for`/`read_all` (the `aw record-history` reader of a leftover or
exported file), and the inline-history parsing helpers shared with `ipd_lifecycle`."""

from __future__ import annotations

import json
import re as _re
from pathlib import Path
from typing import List, Tuple as _Tuple

from agent_workflows import artifact_meta as _meta

SIDECAR_RELPATH = ".aw/records/history.jsonl"

# Front-matter directive the managed record files carry (spec G4); Order 03 / templates write it.
MANAGED_BY_DIRECTIVE = "- Managed-by: aw (status + history are managed by the aw CLI; do not hand-edit them)"


def history_path(repo_root) -> Path:
    """The ONE GLOBAL history sidecar path for a repo root: `.aw/records/history.jsonl`."""
    from agent_workflows.project_context import project_records_dir

    return project_records_dir(repo_root) / "history.jsonl"


def read_for(repo_root, id6: str) -> List[dict]:
    """Every history record for `id6`, in file (chronological append) order. `[]` if the sidecar is
    missing; skips any line that is not valid JSON."""
    return [r for r in read_all(repo_root) if r.get("id6") == id6]


def read_all(repo_root) -> List[dict]:
    """Every history record in the sidecar (all id6s), in file order. `[]` when missing; skips any
    line that fails `json.loads`."""
    p = history_path(repo_root)
    if not p.is_file():
        return []
    out: List[dict] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


# --------------------------------------------------------------------------------------
# Inline history parsing helpers (shared with ipd_lifecycle)
# --------------------------------------------------------------------------------------

# Parse "workflow" + "actor" out of the free tail when it matches "<workflow> (<actor>): <message>".
#
# LAZY ACTOR CAPTURE, for the reason spelled out at `ipd_lint._HISTORY_ATTRIB_RE` (plan 58vog-kom81 E-08b).
# `[^)]*` stopped at the first `)`, so a parenthesized actor did not parse here either, and this
# pattern is not merely cosmetic: it feeds `ipd_lifecycle._plan_status_events`, so
# `derive_plan_status` read a plan whose newest record was a parenthesized `executed` as still being
# in its PREVIOUS status (measured: `approved` instead of `executed`), and `check_engine.
# check_lifecycle_transitions` consumes the same events. Measured over all 3073 tracked history
# records: the lazy form changes the captures of ZERO previously-parsing records and newly parses 329.
#
# STILL DELIBERATELY `\S+` FOR THE WORKFLOW TOKEN. 150 records carry a MULTI-WORD middle (e.g.
# `- 2026-07-26 fleshed to a design spec from research (actor): msg`) and remain unparsed here. That is
# a separate defect: fixing it means deciding what the workflow token IS, which is a grammar change
# rather than a bound widening, and it affects only this sidecar migration path (no gate). Left out of
# 58vog-kom81 on purpose; see that plan's Deferred section.
_TAIL_RE = _re.compile(r"^(?P<workflow>\S+)\s*\((?P<actor>.*?)\):\s*(?P<message>.*)$")


def _inline_history_records(text: str) -> List[str]:
    """Return the raw '- YYYY-MM-DD ...' record lines inside the file's ## Workflow history block."""
    return _meta.history_records(text).records


def _parse_record_line(line: str) -> _Tuple[str, str, str, str]:
    """(date, workflow, actor, message) from one record line. date is guaranteed by the caller."""
    date = _meta.history_record_date(line)
    if date is None:
        raise ValueError(f"not a workflow-history record: {line!r}")
    tail = line[len("- " + date) :].strip()
    tm = _TAIL_RE.match(tail)
    if tm:
        return (
            date,
            tm.group("workflow"),
            tm.group("actor"),
            tm.group("message").strip(),
        )
    return date, "", "", tail

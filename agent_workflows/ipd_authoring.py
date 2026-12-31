"""IPD authoring tools: `aw ipd scaffold` and non-destructive `aw ipd sync` (Order 03).

`scaffold` writes a new conformant IPD skeleton from the canonical schema. `sync` assigns stable
ids to newly-authored execution leaves, maintains the allocation watermark, and appends matching
pending validation skeletons WITHOUT rewriting existing identity or authored content.

Both are the only writing `aw ipd` operations and follow the writing-command safety contract
(spec Section 6.2): dry-run by default, explicit ``--apply`` to write, atomic write-to-temp-rename,
scaffold refuses to overwrite without ``--overwrite``, sync refuses destructive change once
execution has begun, exit 0/1/2 (an internal failure is never reported as a successful write).

Stdlib-only, Python 3.9 compatible. Consumes ``agent_workflows.ipd_schema`` and the Order-02 parser
in ``agent_workflows.ipd_lint``; it restates no structure.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from agent_workflows import artifact_core as _core
from agent_workflows import ipd_lint as LINT
from agent_workflows import ipd_schema as S
from agent_workflows import record_placement as _rp

# The schema-owned unassigned-leaf placeholder: an execution-section top-level task item whose
# first text token is exactly this marker is an unassigned leaf that `sync` will number.
UNASSIGNED_MARKER = "E-NEW"

# --------------------------------------------------------------------------------------
# Scaffold
# --------------------------------------------------------------------------------------

# The stable placeholder child id6 used in the scaffold's child table and checklist row (plan 24tuf-yin75 E-04).
_ORCH_PLACEHOLDER_CHILD_ID6 = "c0ch01"

# Per-heading placeholder body used in a fresh skeleton (kept minimal but conformant).
_SECTION_BODY = {
    S.H_WORKFLOW_HISTORY: "- {date} draft ({author}): created.",
    S.H_GOAL: "TODO: one or two sentences on what this plan achieves and why.",
    S.H_PROJECT_CONVENTIONS: (
        # citeanchor 99sok-xoj73 E-02: the anchor convention is emitted HERE, in the skeleton an author
        # reads while writing Findings, and not only in the spec, because an author writing a Findings
        # table is not reading the IPD spec at that moment. Measured on the pending corpus: 81 of 89
        # plans carry `file:line` citations, so the current DEFAULT behavior is to reach for an offset,
        # and the scaffold is the surface that changes a default. ONE LINE ON PURPOSE: the skeleton's
        # value is that it gets read, and every line added lowers the odds the next one is.
        #
        # DO NOT add this string to `_AUTHORING_PLACEHOLDERS` below. That tuple means "still a stub";
        # this is PERMANENT guidance an author is not expected to delete, so listing it would make
        # every plan look forever-unfinished and silence the `check.ipd-draft-ready-to-review` nudge.
        "- TODO: relevant conventions discovered during Step 0.\n"
        "- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number "
        "only appended to one of those and never alone: an offset expires before this plan executes "
        "(advisory `IPD-C801`)."
    ),
    S.H_FINDINGS: "TODO: findings table or notes.",
    S.H_PROPOSED: "TODO: ordered, validatable proposed changes.",
    S.H_DEFERRED: "TODO: deferred / out of scope, with reason (or 'none').",
    S.H_SCOPE_CHECK: "- Over-scope: none.\n- Under-scope: TODO.",
    S.H_REQUIRED_TESTS: "TODO: how the executed plan is verified.",
    S.H_SPEC_SYNC: "TODO: specs/docs to update, or 'N/A with reason'.",
    S.H_CHILD_IPDS: (
        "| Order | Id | File | What it does | Depends on |\n"
        "|---|---|---|---|---|\n"
        f"| 01 | `{_ORCH_PLACEHOLDER_CHILD_ID6}` | TODO child plan filename | TODO what it does. | none |"
    ),
    S.H_COMPLETION: '- TODO: each whole-Set criterion, ending with "Owner: <child-id6>" naming the child plan that performs it.',
    S.H_CROSS_IPD: "- TODO: each cross-child consistency check, naming the child plan (by id6) that performs it; a check no child performs needs a new child plan.",
}

# Kind-aware section body overrides for orchestrator plans (IPD 81qib-foj41 E-02).
_ORCH_SECTION_BODY = {
    S.H_REQUIRED_TESTS: "TODO: this plan runs no tests; name the child plan (by id6) that performs the whole-Set measurement.",
}

_EXEC_INTRO = (
    "Execution-state rule: mark an `E-*` item complete only after performing the action. "
    "That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold "
    "much in its head. Each E-item is one focused step (one concern, about one file) and its "
    "V-item names each unit it covers with its own check; aim for about 5 E-items and 8 work "
    "Scope-Paths (guidance, `IPD-Z603`). When an item bundles multiple concerns, split the E-item "
    "inside this plan first; split into separate child IPDs only when independent execution, "
    "verification, recovery, authorization, or delivery materially improves the whole job. "
    "Accepted execution states: "
    + ", ".join(sorted(S.EXEC_STATES))
    + "; terminal gate demands 'performed'."
)
_ORCH_EXEC_INTRO = (
    "Execution-state rule: mark an `E-*` item complete only after performing the action. "
    "That mark is not validation. Coordinator rule: an orchestrator carries one `CONFIRM` check "
    "per child plan (no implementation work and no `IPD-Z603` implementation sizing targets). "
    "Accepted execution states: "
    + ", ".join(sorted(S.EXEC_STATES))
    + "; terminal gate demands 'performed'."
)
_VALID_INTRO = (
    "Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item "
    "complete from memory or from the matching execution checkmark. "
    "Accepted validation results: "
    + ", ".join(sorted(S.VALIDATION_RESULTS))
    + "; terminal gate demands 'pass'. "
    "Runtime-demonstration reachability rule: for each `V-*` item demanding the software be "
    "observed acting (such as a run, a dispatch, or a transition)—as distinct from items "
    "demanding a diff, a file's content, or a test result, which are reachable by construction—"
    "name the code path that produces the observation or the sibling `E-*` that creates it, "
    "else the demand is UNDER-SCOPE."
)


def _exec_placeholder_leaf(kind: str = "child") -> str:
    # A fresh scaffold ships one already-assigned E-01 leaf (watermark 01) so it lints conforming
    # immediately. Authors add further work as `E-NEW` leaves and run `aw ipd sync` to assign them.
    # An orchestrator emits a conforming typed child-tracking row (plan 21naj-qug99 E-02).
    if kind == S.KIND_ORCHESTRATOR:
        action_line = LINT.render_orchestrator_row(
            ident="E-01",
            child_id6=_ORCH_PLACEHOLDER_CHILD_ID6,
            status="executed",
        )
        receipt_line = ""
    else:
        action_line = "- [ ] E-01 TODO one observable action."
        receipt_line = "  - Action receipt:\n"
    return (
        "### Task group 1: TODO\n\n"
        f"{action_line}\n"
        "  - Depends on: none\n"
        "  - Expected outcome: TODO observable result.\n"
        f"{receipt_line}"
        "  - Execution state: pending\n\n"
        f"Add further leaves as `- [ ] {UNASSIGNED_MARKER} <action>` and run `aw ipd sync` to assign ids."
    )


def _validation_placeholder() -> str:
    return (
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: TODO falsifiable evidence.\n"
        "  - Observed evidence:\n"
        "  - Result: pending"
    )


def _gate_body() -> str:
    return (
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n\n"
        "TODO: approval + execution gate prose (execution contract, post-gate lifecycle move)."
    )


# --------------------------------------------------------------------------------------
# Authoring-placeholder predicate (agentadhere Phase 1, IPD 80raw-xed61 E-03; catalog invariant I-12).
# --------------------------------------------------------------------------------------

# The ANCHORED scaffold placeholder markers emitted by `build_skeleton` above (OQ-02: match the
# LITERAL scaffold tokens, NOT a bare `TODO` or `TODO.` substring, so legitimate prose containing
# the word "TODO" never false-positives). Each entry is a substring that appears in the post-cutover
# body skeleton and is meant to be REPLACED by the author. Metadata-log placeholders (`scope_paths`
# starting with `TODO`, or `item_dependencies`/`priority`/`work_kind` equal to `unresolved`) are
# checked against `artifact_meta.State` in `authoring_placeholders_resolved`.
_AUTHORING_PLACEHOLDERS = (
    _SECTION_BODY[
        S.H_GOAL
    ],  # "TODO: one or two sentences on what this plan achieves and why."
    "- [ ] E-01 TODO one observable action.",
    "  - Expected outcome: TODO observable result.",
    "  - Required evidence: TODO falsifiable evidence.",
    "### OQ-01: TODO a question",
    "TODO: approval + execution gate prose",
    _SECTION_BODY[S.H_COMPLETION],
    _SECTION_BODY[S.H_CROSS_IPD],
    _ORCH_SECTION_BODY[S.H_REQUIRED_TESTS],
    UNASSIGNED_MARKER,  # any remaining unassigned `E-NEW` leaf means still authoring
)


def _is_todo_scope_placeholder(value: Any) -> bool:
    """True when a logged ``scope_paths`` value still carries a scaffold ``TODO`` placeholder."""
    if isinstance(value, str):
        s = value.strip()
        return s == "TODO" or s.startswith(("TODO ", "TODO(", "TODO:"))
    if isinstance(value, list):
        return any(_is_todo_scope_placeholder(item) for item in value)
    return False


def authoring_placeholders_resolved(
    plan_text: str, *, state: Optional[Any] = None
) -> bool:
    """True iff a plan has NONE of the anchored scaffold authoring placeholders.

    Checks both the body text (literal anchored scaffold markers, never bare ``TODO``/``TODO.``)
    and, when ``state`` (an ``artifact_meta.State``) is supplied, unresolved metadata-log
    placeholders (``scope_paths`` starting with ``TODO``, or ``item_dependencies``, ``priority``,
    or ``work_kind`` equal to ``unresolved``). While ANY placeholder remains, the plan is still a
    stub and MUST NOT be nudged toward ``to-review``.
    """
    if any(marker in plan_text for marker in _AUTHORING_PLACEHOLDERS):
        return False
    if state is not None:
        st_fields = getattr(state, "fields", None)
        if isinstance(st_fields, dict):
            if _is_todo_scope_placeholder(st_fields.get("scope_paths")):
                return False
            dep = st_fields.get("item_dependencies")
            if (
                isinstance(dep, str)
                and dep.strip().lower() == S.ITEM_DEPENDENCIES_UNRESOLVED
            ):
                return False
            if (dep is None or (isinstance(dep, list) and not dep)) and str(
                st_fields.get("dependency_declaration") or ""
            ).strip().lower() == S.ITEM_DEPENDENCIES_UNRESOLVED:
                return False
            prio = st_fields.get("priority")
            if (
                prio is not None
                and str(prio).strip().lower() == S.PLAN_PRIORITY_UNRESOLVED
            ):
                return False
            wk = st_fields.get("work_kind")
            if (
                wk is not None
                and str(wk).strip().lower() == S.PLAN_WORK_KIND_UNRESOLVED
            ):
                return False
    return True


def normalize_author(author: str) -> str:
    """The author string in the shape the history readers and the setter guard accept.

    Parentheses become the `key=value` form :func:`oc_runipd.driver_actor` already emits, so the
    tooling stops PRODUCING a shape its own setter refuses (plan 58vog-kom81 E-05, resolving OQ-02).

    WHY THIS EXISTS, since a cosmetic front-matter field looks harmless. ``--author`` reaches TWO
    places, not one: the ``- Author:`` field AND the scaffold's own first history line,
    ``- <date> draft (<author>): created.``. A parenthesized author therefore made scaffold WRITE an
    unparseable history record into every new plan, and 274 of 638 tracked plans carry that shape in
    the field agents then copy into ``--actor``. Normalizing here fixes both write sites at once.

    NORMALIZED, NOT REFUSED, and the CALLER MUST SAY SO: the maintainer's OQ-02 ruling took a third
    option over this plan's own recommendation of a silent rewrite - normalize, but print one line
    telling the caller the value changed, because otherwise the string the user typed is not the
    string recorded. A scaffold call that rewrites the author SILENTLY does not satisfy OQ-02.
    ``run_scaffold`` emits that notice; keep it one line and not styled as an error.

    Pure. Returns the input unchanged (only stripped) when it carries no parenthesis, so the common
    case is untouched and no existing plan's rendering moves.
    """
    text = (author or "").strip()
    if "(" not in text and ")" not in text:
        return text
    # `opencode (its_direct/some-model)` -> `opencode model=its_direct/some-model`, matching
    # `driver_actor`'s rule. A parenthetical that is not a bare model (contains whitespace or an `=`
    # already) is flattened rather than key-tagged, since inventing a key for arbitrary prose would
    # be a guess; either way the result is parenthesis-free, which is what the guard requires.
    m = re.match(r"^(?P<head>[^(]*?)\s*\((?P<inner>.*)\)\s*$", text)
    if m:
        head = m.group("head").strip()
        inner = m.group("inner").strip().replace("(", "").replace(")", "")
        if head and inner:
            tagged = inner if ("=" in inner or " " in inner) else f"model={inner}"
            return f"{head} {tagged}"
        return (head or inner).strip()
    return text.replace("(", "").replace(")", "").strip()


def build_skeleton(
    *,
    kind: str,
    title: str,
    author: str,
    when: str,
    set_name: Optional[str],
    order: Optional[int],
    plan_id: Optional[str] = None,
    priority: Optional[str] = None,
    work_kind: Optional[str] = None,
    from_backlog: Optional[str] = None,
    blocks_release: Optional[str] = None,
    history_date: Optional[str] = None,
    history_record: bool = True,
) -> str:
    """Return a conformant post-cutover IPD body skeleton for ``kind`` from ``ipd_schema``.

    Under spec ``45xew-rij49`` Section 4.1, plan metadata and workflow history live in
    ``.aw/records/meta/<id6>.jsonl`` and the two-key YAML mirror is prepended by
    ``artifact_meta.create``. This function therefore emits NO metadata bullet block and NO
    ``## Workflow history`` section, starting its H2 sequence at ``## Goal`` to match
    ``ipd_schema.H2_ORDER_BY_KIND[kind]`` and the post-cutover templates ``ipd.md`` and
    ``orchestrator-ipd.md``.

    The full parameter signature is kept backward-compatible for existing callers; metadata
    parameters (``set_name``, ``order``, ``plan_id``, ``priority``, ``work_kind``,
    ``from_backlog``, ``blocks_release``, ``history_date``, ``history_record``) are accepted
    without emitting legacy bullets into the body.
    """
    _ = (
        set_name,
        order,
        plan_id,
        priority,
        work_kind,
        from_backlog,
        blocks_release,
        history_date,
        history_record,
    )
    author = normalize_author(author)
    order_seq = S.H2_ORDER_BY_KIND[kind]
    lines: List[str] = []
    lines.append(f"# IPD: {title}")
    lines.append("")
    lines.append(_core.writing_standard_pointer("plan"))
    lines.append("")
    for h in order_seq:
        lines.append(f"## {h}")
        lines.append("")
        if h == S.H_EXECUTION:
            lines.append(
                _ORCH_EXEC_INTRO if kind == S.KIND_ORCHESTRATOR else _EXEC_INTRO
            )
            lines.append("")
            lines.append(_exec_placeholder_leaf(kind=kind))
        elif h in (S.H_VALIDATION_CHILD, S.H_VALIDATION_ORCH):
            lines.append(_VALID_INTRO)
            lines.append("")
            lines.append(_validation_placeholder())
        elif h == S.H_OPEN_QUESTIONS:
            lines.append("None.")
            lines.append("")
            lines.append(
                "<!-- To add an open question that requires a human decision, run:"
            )
            lines.append("     aw oq add <id6> --from-json <FILE|->")
            lines.append(
                "     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->"
            )
        elif h == S.H_APPROVAL_GATE:
            lines.append(_gate_body())
        else:
            if kind == S.KIND_ORCHESTRATOR and h in _ORCH_SECTION_BODY:
                body = _ORCH_SECTION_BODY[h]
            else:
                body = _SECTION_BODY.get(h, "TODO.")
            lines.append(body.format(date=when, author=author))
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def _atomic_write(path: Path, text: str) -> None:
    """Write-to-temp-then-rename so an interrupted apply never leaves a partial file (core).

    DELEGATES rather than duplicating, which is the repository's one-mechanism convention
    (``oc_models._atomic_write`` already states it). This body USED to be a byte-for-byte copy of the
    core helper's, and that duplication had a real cost: PLANS are the highest-volume artifact an agent
    writes, ``aw ipd scaffold``/``aw ipd sync`` write them through HERE, and so normalizing only
    ``artifact_core.atomic_write`` would have left plans un-normalized -- the exact churn the
    normalization exists to remove, on the exact tree it matters most for. Delegating means plans
    inherit the markdown trailing-whitespace normalization automatically.
    """
    _core.atomic_write(path, text, prefix=".ipd-tmp-")


def _declared_plan_id(text: str) -> Optional[str]:
    """The plan's own ``- Id:`` id6 read from its metadata block via ``artifact_meta``, or None."""
    if not text:
        return None
    from agent_workflows import artifact_meta as _meta

    state = _meta.read_text(_meta.metadata_region(text), record_type="ipd")
    value = (state.id6 or "").strip()
    return value if _core.is_valid_artifact_id(value) else None


def _plans_root_for(path: Path) -> Optional[Path]:
    """Find the plans dir enclosing ``path`` (walk up), or resolve via router."""
    from agent_workflows.record_producers import resolve_record_path

    for parent in [path] + list(path.parents):
        try:
            cand = resolve_record_path("plans", target_repo=str(parent))
            if cand.is_dir():
                return cand
        except Exception:
            pass
        if parent.name == "plans":
            return parent
    return None


def _existing_plan_ids(target_path: Path) -> set:
    """Collect every `- Id:` already present across plans/** (for collision checks)."""

    ids: set = set()
    root = _plans_root_for(target_path.resolve())
    if root is None:
        return ids
    for f in root.rglob("*.md"):
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        declared = _declared_plan_id(text)
        if declared:
            ids.add(declared)
    return ids


def _refuse_scaffold(msg: str, ctx=None, command: str = "ipd scaffold") -> int:
    from agent_workflows.renderers import emit_usage_refusal

    if ctx is not None and (ctx.is_agent or ctx.is_json):
        sys.stderr.write(f"error: {msg}\n")
        return emit_usage_refusal(command, msg, f"aw {command} --help", ctx)
    print(f"error: {msg}")
    return 2


def _next_free_child_order(repo_root: Path, set_name: str) -> int:
    """Return the smallest child Order (>= 1) not already used by a plan in ``set_name``.

    Scans every plan in the Set across all disposition directories through the metadata cache, so
    a quick plan created without ``--order`` never duplicates an Order (spec `96kuv-bif43` 7.1).
    """
    from agent_workflows import artifact_meta as _meta

    used: set = set()
    ctx = _meta.legacy_context(repo_root)
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        res = _meta.query(
            type="ipd",
            set_id=set_name,
            match_legacy_raw_set=True,
            include_invalid=True,
            project_context=ctx,
        )
    for st in res.rows:
        if isinstance(st.order_nn, int) and st.order_nn >= 1:
            used.add(st.order_nn)
    order = 1
    while order in used:
        order += 1
    return order


def _quick_admission_message(violations: Any) -> str:
    """One refusal message naming every violated Section 3.2 rule and its offending path."""
    parts: List[str] = []
    for v in violations:
        part = f"rule {v.rule} ({v.rule_name}): {v.message}"
        if v.path is not None and v.path != "":
            part += f" [path: {v.path}]"
        parts.append(part)
    return (
        "quick pipeline admission refused (spec 96kuv-bif43 Section 3.2); no file written: "
        + "; ".join(parts)
    )


class _ScaffoldOverwriteRefusal(Exception):
    """Internal control-flow exception for overwrite refusals during scaffold."""

    def __init__(self, target: str) -> None:
        super().__init__(target)
        self.target = target


class _ScaffoldContainmentRefusal(Exception):
    """Internal control-flow exception for records-root containment refusals during scaffold."""


def _setid_length_guard(
    setid,
    *,
    verb: str,
    repo_root=None,
    ctx=None,
    own_id: Optional[str] = None,
    forbidden_ids: Optional[Any] = None,
    command: str = "ipd scaffold",
) -> int:
    """Apply the shared setid mnemonic and length guard, printing its error/warning. 0 to proceed, 2 to refuse.

    Delegates to :func:`config.validate_setid_for_authoring` (spec 76yeh-wib20 R2) and never re-spells
    mnemonic or length comparisons locally; this wrapper only decides how `aw ipd scaffold` reports
    it (stderr under `--agent`/`--json`, stdout otherwise).
    """
    from pathlib import Path as _Path

    from agent_workflows import config as _config

    if repo_root is None:
        try:
            from agent_workflows import project_context as _ctx

            repo_root = _ctx.find_project_root(_Path.cwd()) or _Path.cwd()
        except Exception:
            repo_root = _Path.cwd()
    err, warn = _config.validate_setid_for_authoring(
        repo_root,
        setid,
        verb=verb,
        own_id=own_id,
        forbidden_ids=forbidden_ids,
    )
    if err:
        return _refuse_scaffold(err, ctx, command)
    if warn:
        if ctx is not None and (ctx.is_agent or ctx.is_json):
            print(f"note: {warn}", file=sys.stderr)
        else:
            print(f"note: {warn}")
    return 0


def run_quick(args: argparse.Namespace) -> int:
    """`aw ipd quick`: create a quick-pipeline child plan (spec `96kuv-bif43` Section 7.1).

    Delegates to :func:`run_scaffold` so `aw ipd quick` and `aw ipd scaffold --quick` share one
    implementation; only the command attribution (machine output, refusal records, actor) differs.
    """
    if getattr(args, "plan_role", None) is None and getattr(args, "kind", None) is None:
        args.plan_role = S.KIND_CHILD
    args.quick = True
    return run_scaffold(args, command="ipd quick")


def run_scaffold(args: argparse.Namespace, *, command: str = "ipd scaffold") -> int:
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import lane_containment as _lc
    from agent_workflows import plans_refs as _refs
    from agent_workflows import project_context as _ctx
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        Change,
        CommandResult,
        select_output,
    )

    ctx = select_output(args)
    verb = f"aw {command}"
    quick = bool(getattr(args, "quick", False)) or command == "ipd quick"

    def _refuse(msg: str) -> int:
        return _refuse_scaffold(msg, ctx, command)

    def _note(msg: str) -> None:
        if ctx.is_agent or ctx.is_json:
            print(msg, file=sys.stderr)
        else:
            print(msg)

    repo_root = _ctx.resolve_verb_repo_root(getattr(args, "dir", None))
    kind = getattr(args, "plan_role", None)
    if kind is None:
        kind = getattr(args, "kind", None)
    if kind is None and quick:
        kind = S.KIND_CHILD
    if kind not in S.KINDS:
        return _refuse("--plan-role must be child or orchestrator")
    title = getattr(args, "title", None)
    target = getattr(args, "path", None)
    if not title:
        return _refuse("--title is required")
    set_name = getattr(args, "set", None)
    order = getattr(args, "order", None)
    if set_name is None or set_name == "":
        return _refuse("--set is required")
    if order is None and not quick:
        return _refuse("--order is required")

    if quick:
        # Spec 96kuv-bif43 Section 3.2 / 7.1: every creation-decidable admission rule is checked HERE,
        # before scope canonicalization, id allocation, or any write, and a violation refuses rather
        # than falling back to a standard plan.
        if kind != S.KIND_CHILD:
            return _refuse(
                "quick pipeline admission refused (spec 96kuv-bif43 Section 3.2 rule 1, "
                "orchestrator exclusion): a quick plan must be a child plan; no file written"
            )
        if getattr(args, "attended", None) is not None:
            return _refuse(
                "quick pipeline admission refused (spec 96kuv-bif43 Section 3.2 rule 3, attended "
                "execution required): --attended cannot be combined with the quick pipeline; "
                "no file written"
            )
        if getattr(args, "main_checkout", None) is not None:
            return _refuse(
                "quick pipeline admission refused (spec 96kuv-bif43 Section 3.2 rule 3, attended "
                "execution required): --main-checkout cannot be combined with the quick pipeline; "
                "no file written"
            )
        from agent_workflows import config as _config
        from agent_workflows import quick_pipeline as _qp

        admission = _qp.evaluate_creation_admission(
            getattr(args, "scope_paths", None),
            _config.quickpipe_excluded_paths(repo_root),
        )
        if not admission.admitted:
            return _refuse(_quick_admission_message(admission.violations))

    explicit_plan_id: Optional[str] = None
    if target:
        _pre_match = _refs._CLUSTERED_RE.match(Path(target).name)
        if _pre_match and _pre_match.group("type") == "ipd":
            explicit_plan_id = _pre_match.group("id6")
    raw_from_backlog = getattr(args, "from_backlog", None)
    fb_ids: tuple[str, ...] = ()
    from_backlog: Optional[str] = None
    if raw_from_backlog is not None:
        raw_fb_str = str(raw_from_backlog)
        if S.source_link_is_absent(raw_fb_str):
            return _refuse(
                f"--from-backlog requires one or more valid backlog IDs (got {raw_fb_str!r})",
            )
        norm_tokens: List[str] = []
        for seg in raw_fb_str.split(","):
            cleaned_seg = seg.strip(" \t")
            if not cleaned_seg:
                return _refuse(
                    f"--from-backlog contains an empty segment: {raw_fb_str!r}",
                )
            norm = _core.normalize_artifact_id_lookup(cleaned_seg)
            if norm is None:
                return _refuse(
                    f"--from-backlog contains a malformed backlog ID {cleaned_seg!r}",
                )
            norm_tokens.append(norm)
        fb_cls = S.classify_from_backlog(", ".join(norm_tokens))
        if fb_cls.verdict != S.SOURCE_LINK_USABLE:
            detail_parts: List[str] = []
            if fb_cls.duplicate_tokens:
                detail_parts.append(
                    f"duplicate ID(s): {', '.join(fb_cls.duplicate_tokens)}"
                )
            if fb_cls.malformed_tokens:
                detail_parts.append(
                    f"malformed token(s): {', '.join(repr(t) for t in fb_cls.malformed_tokens)}"
                )
            detail = "; ".join(detail_parts) or f"got {raw_fb_str!r}"
            return _refuse(
                f"--from-backlog must be one or more unique valid backlog IDs ({detail})",
            )
        fb_ids = fb_cls.ids
        from_backlog = ", ".join(fb_ids)

    # Validate raw unstripped --set against mnemonic syntax, length thresholds, existing repo IDs,
    # explicit clustered plan_id, and --from-backlog ids BEFORE any allocation or write (spec 76yeh-wib20 R2).
    rc = _setid_length_guard(
        set_name,
        repo_root=repo_root,
        verb=verb,
        ctx=ctx,
        own_id=explicit_plan_id,
        forbidden_ids=set(fb_ids) if fb_ids else None,
        command=command,
    )
    if rc != 0:
        return rc
    if order is None:
        # Quick mode only (the non-quick path refused above): the lowest free child Order in the Set.
        order = _next_free_child_order(repo_root, set_name)
    if kind == S.KIND_ORCHESTRATOR and order != 0:
        return _refuse("orchestrator Order must be 0")
    if kind == S.KIND_CHILD and order < 1:
        return _refuse("child Order must be >= 1")
    author = getattr(args, "author", None) or os.environ.get("AW_IPD_AUTHOR")
    if not author:
        return _refuse("--author is required (or set AW_IPD_AUTHOR)")
    # OQ-02, as the maintainer ruled it: NORMALIZE the author, AND SAY SO. A silent rewrite would
    # mean the string the caller typed is not the string recorded, which is a small surprise of its
    # own; one line removes it without refusing an otherwise harmless call. Deliberately NOT styled
    # as an error (this is a cosmetic field), and printed only when the value actually changed.
    _author_normalized = normalize_author(author)
    if _author_normalized != author.strip():
        notice = (
            f"note: normalized --author to {_author_normalized!r} (parentheses are not used in an "
            "actor/author; qualifiers are rendered key=value so history records stay parseable)"
        )
        if ctx.is_agent or ctx.is_json:
            print(notice, file=sys.stderr)
        else:
            print(notice)
    author = _author_normalized
    # planprio 17mox-xoc89 E-10 (maintainer ruling 2026-09-24): Priority and Work-Kind are set WHERE THE
    # WORK IS FIRST RECORDED. With `--from-backlog` that is the backlog item, so both are INHERITED
    # from it (with its Blocks-Release, so the gate travels with the work). Without it, this scaffold
    # IS the first recording, so both must be passed. An explicit flag overrides the item's value.
    # Refusing here, rather than writing `unresolved`, is what keeps the approval-time refusal a
    # backstop that should never fire.
    priority = getattr(args, "priority", None)
    work_kind = getattr(args, "work_kind", None)
    blocks_release: Optional[str] = None
    if fb_ids:
        from agent_workflows import backlog as _backlog
        from agent_workflows import check_engine as _ce

        resolved_items: List[tuple[str, Any]] = []
        for bid in fb_ids:
            _item = _backlog.find_item(repo_root, bid)
            if _item is None:
                return _refuse(
                    f"--from-backlog {bid}: no backlog item has that id",
                )
            resolved_items.append((bid, _item))

        if not priority:
            _prio_rank = {"low": 1, "medium": 2, "high": 3}
            present_prios = [it.priority for _bid, it in resolved_items if it.priority]
            if present_prios:
                priority = max(present_prios, key=lambda p: _prio_rank.get(p, 0))

        if not work_kind:
            distinct_kinds = list(
                dict.fromkeys(it.kind for _bid, it in resolved_items if it.kind)
            )
            if len(distinct_kinds) == 1:
                work_kind = distinct_kinds[0]
            elif len(distinct_kinds) > 1:
                conflict_desc = ", ".join(
                    f"{bid}={it.kind}" for bid, it in resolved_items if it.kind
                )
                return _refuse(
                    f"--from-backlog items carry conflicting work kinds ({conflict_desc}); "
                    "pass --work-kind explicitly",
                )

        gated_items = [
            (bid, it.blocks_release.strip())
            for bid, it in resolved_items
            if isinstance(it.blocks_release, str) and it.blocks_release.strip()
        ]
        if gated_items:
            first_bid, first_gate = gated_items[0]
            for other_bid, other_gate in gated_items[1:]:
                if not _ce._same_release(repo_root, first_gate, other_gate):
                    return _refuse(
                        f"--from-backlog items carry conflicting release gates "
                        f"({first_bid}={first_gate}, {other_bid}={other_gate}); "
                        "resolve the release gate conflict before scaffolding",
                    )
            blocks_release = first_gate
    missing = [
        flag
        for flag, value in (("--priority", priority), ("--work-kind", work_kind))
        if not value
    ]
    if missing:
        if len(fb_ids) > 1:
            where = f"backlog items {from_backlog} do not carry it; pass it explicitly"
        elif from_backlog:
            where = f"backlog item {from_backlog} does not carry it; pass it explicitly"
        else:
            where = "pass it, or pass --from-backlog <id6> to inherit both from the backlog item"
        return _refuse(f"{' and '.join(missing)} required ({where})")
    from agent_workflows import backlog as _bk_vocab

    if priority not in _bk_vocab.PRIORITIES:
        return _refuse(
            f"priority must be one of {sorted(_bk_vocab.PRIORITIES)}: {priority!r}",
        )
    if work_kind not in _bk_vocab.KINDS:
        return _refuse(
            f"work kind must be one of {sorted(_bk_vocab.KINDS)}: {work_kind!r}",
        )
    # Spec 96kuv-bif43 R-11 / Section 6.2: an explicit --blocks-release wins (`-` files the plan
    # ungated) and an explicit release reference must resolve, exactly as `aw backlog new` refuses an
    # unresolvable one. In quick mode the default comes ONLY from `backlog.decide_gate_default`, the
    # single authority shared with backlog creation, so no plan-local copy of the decision exists.
    raw_blocks_release = getattr(args, "blocks_release", None)
    explicit_blocks_release: Optional[str] = None
    if raw_blocks_release is not None:
        explicit_blocks_release = str(raw_blocks_release).strip()
        if not explicit_blocks_release:
            return _refuse(
                "--blocks-release requires a release id6, 'next', or '-' to file ungated"
            )
        if explicit_blocks_release == "-":
            blocks_release = None
        else:
            from agent_workflows import releases as _releases

            if _releases.resolve_release(repo_root, explicit_blocks_release) is None:
                return _refuse(
                    f"--blocks-release {explicit_blocks_release!r} does not resolve to a "
                    "release record"
                )
            blocks_release = explicit_blocks_release
    # Validate raw --summary before stripping and before allocation so trailing newlines,
    # control characters, or overlong values exit 2 with nothing minted or written (D-3).
    raw_summary = getattr(args, "summary", None)
    short_description: Optional[str] = None
    if raw_summary is not None:
        from agent_workflows import attention_contract as _att

        raw_summary_str = str(raw_summary)
        summary_err = _att.refuse_unsafe_descriptive(
            verb, "--summary", raw_summary_str, bound_length=True
        )
        if summary_err:
            return _refuse(summary_err)
        stripped_summary = raw_summary_str.strip()
        if stripped_summary:
            short_description = stripped_summary

    raw_scope_paths = getattr(args, "scope_paths", None)
    scope_paths_field: object = (
        "TODO (comma-separated repo-relative paths or pathspecs)"
    )
    if raw_scope_paths is not None:
        parsed_scope, scope_err = S.canonical_scope_paths(raw_scope_paths)
        if scope_err is not None or parsed_scope is None:
            return _refuse(f"--scope-paths: {scope_err}")
        scope_paths_field = parsed_scope

    raw_attended = getattr(args, "attended", None)
    attended_value: Optional[str] = None
    if raw_attended is not None:
        norm_att = str(raw_attended).strip().lower()
        if norm_att != S.ATTENDED_REQUIRED:
            return _refuse(
                f"--attended must be '{S.ATTENDED_REQUIRED}' (got {raw_attended!r})",
            )
        attended_value = S.ATTENDED_REQUIRED

    raw_main_checkout = getattr(args, "main_checkout", None)
    main_checkout_value: Optional[str] = None
    if raw_main_checkout is not None:
        from agent_workflows import attention_contract as _att

        mc_safe_err = _att.refuse_unsafe_descriptive(
            verb,
            "--main-checkout",
            str(raw_main_checkout),
            bound_length=True,
        )
        if mc_safe_err:
            return _refuse(mc_safe_err)
        norm_mc = str(raw_main_checkout).strip().lower()
        if norm_mc != S.MAIN_CHECKOUT_REQUIRED:
            return _refuse(
                f"--main-checkout must be '{S.MAIN_CHECKOUT_REQUIRED}' (got {raw_main_checkout!r})",
            )
        if attended_value != S.ATTENDED_REQUIRED:
            return _refuse(
                f"--main-checkout {S.MAIN_CHECKOUT_REQUIRED} requires --attended {S.ATTENDED_REQUIRED}",
            )
        main_checkout_value = S.MAIN_CHECKOUT_REQUIRED

    raw_local_inputs = getattr(args, "local_inputs", None)
    local_inputs_value: Optional[list[str]] = None
    if raw_local_inputs is not None:
        from agent_workflows import attention_contract as _att

        li_safe_err = _att.refuse_unsafe_descriptive(
            verb,
            "--local-inputs",
            str(raw_local_inputs),
            bound_length=False,
        )
        if li_safe_err:
            return _refuse(li_safe_err)
        parsed_li, li_err = S.parse_local_inputs(str(raw_local_inputs))
        if li_err is not None:
            return _refuse(f"--local-inputs: {li_err}")
        local_inputs_value = parsed_li

    if quick:
        # Decided after every input validation so a refused call prints no gate notice.
        gate_default, gate_notice = _bk_vocab.decide_gate_default(
            repo_root,
            kind=work_kind,
            status="draft",
            explicit_blocks_release=explicit_blocks_release,
            existing_blocks_release=blocks_release,
        )
        if gate_default is not None:
            blocks_release = gate_default
        if gate_notice:
            _note(f"note: {gate_notice}")

    when = date.today().strftime("%Y-%m-%d")
    # History records record UTC per spec 45xew-rij49 Section 4.2b (reusing artifact_core.utc_history_date,
    # added by 34sip-fob64 E-01); human-facing names (- Date: and filename prefixes) remain machine-local
    # per DECISIONS.md D55.
    history_date = _core.utc_history_date()
    apply = bool(getattr(args, "apply", False))
    overwrite = bool(getattr(args, "overwrite", False))

    raw_deps_arg = getattr(args, "dependencies", None)
    if raw_deps_arg is not None and str(raw_deps_arg).strip():
        raw_dep_val = str(raw_deps_arg).strip()
        if raw_dep_val in ("-", S.ITEM_DEPENDENCIES_NONE):
            item_deps_field = S.ITEM_DEPENDENCIES_NONE
        elif raw_dep_val == S.ITEM_DEPENDENCIES_UNRESOLVED:
            item_deps_field = S.ITEM_DEPENDENCIES_UNRESOLVED
        else:
            parsed_deps, _ready, dep_err = S.parse_item_dependencies(raw_dep_val)
            if dep_err is not None:
                return _refuse(
                    f"invalid --dependencies value {raw_dep_val!r}: {dep_err}"
                )
            parsed_deps.sort(key=lambda e: e._sort_key())
            item_deps_field = (
                ", ".join(e.canonical() for e in parsed_deps)
                if parsed_deps
                else S.ITEM_DEPENDENCIES_NONE
            )
    else:
        item_deps_field = "unresolved"

    fields: Dict[str, object] = {
        "status": "draft",
        "title": title,
        "plan_role": kind,
        "set": set_name,
        "order": order,
        "work_kind": work_kind,
        "priority": priority,
        "scope_paths": scope_paths_field,
        "item_dependencies": item_deps_field,
        "author": author,
        "highest_e_allocated": "01",
    }
    if quick:
        fields["pipeline"] = S.PIPELINE_QUICK
    if from_backlog:
        fields["from_backlog"] = from_backlog
    if blocks_release:
        fields["blocks_release"] = blocks_release
    if short_description:
        fields["short_description"] = short_description
    if attended_value:
        fields["attended"] = attended_value
    if main_checkout_value:
        fields["main_checkout"] = main_checkout_value
    if local_inputs_value:
        fields["local_inputs"] = local_inputs_value

    def _emit_overwrite_refusal(target_str: str) -> int:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command=command,
                status="findings",
                exit_code=1,
                summary=f"refusing to overwrite existing path (pass --overwrite): {target_str}",
            )
            return get_renderer(ctx).emit(res, ctx)
        print(
            f"error: refusing to overwrite existing path (pass --overwrite): {target_str}"
        )
        return 1

    def _emit_write_failed(exc: Exception) -> int:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command=command,
                status="cannot-run",
                exit_code=2,
                summary=f"scaffold write failed: {exc}",
            )
            return get_renderer(ctx).emit(res, ctx)
        print(f"error: scaffold write failed: {exc}")
        return 2

    def _resolve_meta_ctx_and_rel(
        cand_path: Path,
    ) -> tuple[Any, Path, Optional[str]]:
        meta_ctx = _meta.legacy_context(repo_root)
        _staged_rec = _lc.companion_staged_records_root(repo_root)
        resolved_path = cand_path.resolve()
        if _staged_rec is not None:
            _staged_res = _staged_rec.resolve()
            try:
                resolved_path.relative_to(_staged_res)
                meta_ctx = type(
                    "_StagedScaffoldCtx",
                    (),
                    {
                        "logical_roots": {
                            **meta_ctx.logical_roots,
                            "records": str(_staged_res),
                        },
                        "physical_classes": getattr(meta_ctx, "physical_classes", {}),
                        "repo_root": getattr(
                            meta_ctx, "repo_root", repo_root.resolve()
                        ),
                        "target_repo": getattr(meta_ctx, "target_repo", None),
                    },
                )()
            except ValueError:
                pass
        records_root = Path(meta_ctx.logical_roots["records"]).resolve()
        rel_dest: Optional[str] = None
        try:
            rel_candidate = resolved_path.relative_to(records_root)
            if resolved_path != records_root:
                rel_dest = rel_candidate.as_posix()
        except ValueError:
            rel_dest = None
        return meta_ctx, records_root, rel_dest

    # Three explicit path/mint branches (spec 76yeh-wib20 R3):
    # (1) Explicit clustered --path carrying plan_id: no allocation; calls artifact_meta.create directly.
    # (2) Explicit non-clustered --path --legacy-name: checks overwrite and containment before allocating,
    #     then routes mint + artifact_meta.create through allocate_and_create.
    # (3) Omitted --path (default clustered path): routes mint + filename assembly + overwrite check +
    #     artifact_meta.create through allocate_and_create.
    if target:
        path = Path(target)
        legacy_name = getattr(args, "legacy_name", False)
        if explicit_plan_id is not None:
            # Branch (1): explicit clustered --path carrying plan_id; never call allocate_and_create.
            if path.exists() and not overwrite:
                return _emit_overwrite_refusal(target)
            meta_ctx, records_root, rel_dest = _resolve_meta_ctx_and_rel(path)
            if rel_dest is None:
                # Post-cutover (spec 4.3) a plan is its `meta/<id6>.jsonl` log, which lives under the
                # records root; a file outside it would have no log.
                return _refuse(
                    f"--path must be under the records root ({records_root}); got {path}",
                )
            plan_id = explicit_plan_id
            skeleton_body = build_skeleton(
                kind=kind,
                title=title,
                author=author,
                when=when,
                set_name=set_name,
                order=order,
                plan_id=plan_id,
                priority=priority,
                work_kind=work_kind,
                from_backlog=from_backlog,
                blocks_release=blocks_release,
                history_date=history_date,
                history_record=False,
            )
            try:
                preview = _meta.create(
                    plan_id,
                    "ipd",
                    fields,
                    skeleton_body,
                    destination=rel_dest,
                    dry_run=not apply,
                    project_context=meta_ctx,
                    actor={"tool": verb},
                    message="created.",
                    overwrite=overwrite,
                )
                text = str(preview["text"])
            except ValueError as exc:
                return _refuse(str(exc))
            except Exception as exc:
                return _emit_write_failed(exc)
        else:
            if not legacy_name:
                return _refuse(
                    "--path must follow clustering grammar "
                    "YYYYMMDD-<setid>-NN-<id6>-<slug>.ipd.md (pass --legacy-name to override)",
                )
            # Branch (2): explicit non-clustered --path --legacy-name.
            if path.exists() and not overwrite:
                return _emit_overwrite_refusal(target)
            meta_ctx, records_root, rel_dest = _resolve_meta_ctx_and_rel(path)
            if rel_dest is None:
                return _refuse(
                    f"--path must be under the records root ({records_root}); got {path}",
                )
            alloc_root = (
                repo_root if getattr(args, "dir", None) else _core.repo_root_of(path)
            )
            legacy_rel_dest = rel_dest

            def _create_legacy(allocated_id: str) -> str:
                skeleton_body = build_skeleton(
                    kind=kind,
                    title=title,
                    author=author,
                    when=when,
                    set_name=set_name,
                    order=order,
                    plan_id=allocated_id,
                    priority=priority,
                    work_kind=work_kind,
                    from_backlog=from_backlog,
                    blocks_release=blocks_release,
                    history_date=history_date,
                    history_record=False,
                )
                preview = _meta.create(
                    allocated_id,
                    "ipd",
                    fields,
                    skeleton_body,
                    destination=legacy_rel_dest,
                    dry_run=not apply,
                    project_context=meta_ctx,
                    actor={"tool": verb},
                    message="created.",
                    overwrite=overwrite,
                )
                return str(preview["text"])

            try:
                plan_id, text_result = _core.allocate_and_create(
                    alloc_root,
                    _create_legacy,
                    existing=_existing_plan_ids(path) | {set_name},
                    dry_run=not apply,
                )
                text = _create_legacy(plan_id) if not apply else str(text_result)
            except _core.ArtifactIdAllocationError as exc:
                return _emit_write_failed(exc)
            except ValueError as exc:
                return _refuse(str(exc))
            except Exception as exc:
                return _emit_write_failed(exc)
    else:
        # Branch (3): omitted --path (default clustered path into pending/).
        explicit_dir = getattr(args, "dir", None)
        if explicit_dir is None and _ctx.find_project_root() is None:
            msg = _ctx.no_project_message(command, repo_root, explicit=False)
            return _refuse(msg)
        staged_records = _lc.companion_staged_records_root(repo_root)
        records_base = (
            staged_records
            if staged_records is not None
            else _ctx.project_records_dir(repo_root)
        )
        pending = (
            records_base
            / "plans"
            / (_rp.target_subdir("plans", "to-review") or "pending")
        )
        slug = _refs._core.kebab_slug(title, 60, "ipd")
        today_compact = date.today().strftime("%Y%m%d")

        def _create_clustered(allocated_id: str) -> tuple[Path, str]:
            name = _refs.clustered_name(
                date=today_compact,
                set_id=set_name,
                order=order,
                id6=allocated_id,
                slug=slug,
                artifact_type="ipd",
            )
            cand_path = pending / name
            if cand_path.exists() and not overwrite:
                if apply:
                    raise FileExistsError(f"destination already exists: {cand_path}")
                raise _ScaffoldOverwriteRefusal(str(cand_path))
            meta_ctx, records_root, rel_dest = _resolve_meta_ctx_and_rel(cand_path)
            if rel_dest is None:
                raise _ScaffoldContainmentRefusal(
                    f"--path must be under the records root ({records_root}); got {cand_path}"
                )
            skeleton_body = build_skeleton(
                kind=kind,
                title=title,
                author=author,
                when=when,
                set_name=set_name,
                order=order,
                plan_id=allocated_id,
                priority=priority,
                work_kind=work_kind,
                from_backlog=from_backlog,
                blocks_release=blocks_release,
                history_date=history_date,
                history_record=False,
            )
            preview = _meta.create(
                allocated_id,
                "ipd",
                fields,
                skeleton_body,
                destination=rel_dest,
                dry_run=not apply,
                project_context=meta_ctx,
                actor={"tool": verb},
                message="created.",
                overwrite=overwrite,
            )
            return cand_path, str(preview["text"])

        try:
            plan_id, created = _core.allocate_and_create(
                repo_root,
                _create_clustered,
                existing=_existing_plan_ids(pending) | {set_name},
                dry_run=not apply,
            )
            if not apply:
                created = _create_clustered(plan_id)
        except _ScaffoldOverwriteRefusal as exc:
            return _emit_overwrite_refusal(exc.target)
        except _ScaffoldContainmentRefusal as exc:
            return _refuse(str(exc))
        except _core.ArtifactIdAllocationError as exc:
            return _emit_write_failed(exc)
        except ValueError as exc:
            return _refuse(str(exc))
        except Exception as exc:
            return _emit_write_failed(exc)

        path, text = created
        target = str(path)

    if not apply:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command=command,
                status="clean",
                exit_code=0,
                summary=f"would write {target} ({text.count(chr(10))} lines)",
                changes=[Change(path=str(path), kind="create", applied=False)],
                data={"path": str(path), "id": plan_id},
                verified=True,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)
        print(f"--- would write {target} ({text.count(chr(10))} lines) ---")
        print(text)
        return 0

    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command=command,
            status="clean",
            exit_code=0,
            summary=f"wrote {target}",
            changes=[Change(path=str(path), kind="create", applied=True)],
            data={"path": str(path), "id": plan_id},
            verified=True,
            complete=True,
        )
        return get_renderer(ctx).emit(res, ctx)

    print(f"wrote {target}")
    return 0


# --------------------------------------------------------------------------------------
# Sync
# --------------------------------------------------------------------------------------

_UNASSIGNED_LEAF_RE = re.compile(rf"^- \[ \] {re.escape(UNASSIGNED_MARKER)}\b(.*)$")
_VALIDATION_HEADING_RE = re.compile(r"^## Validation and cross-check\b")
_GATE_HEADING_RE = re.compile(r"^## Approval and execution gate\b")


def _fmt_suffix(n: int) -> str:
    return f"{n:02d}"


class SyncResult:
    def __init__(self) -> None:
        self.new_text = ""
        self.assigned: List[str] = []
        self.errors: List[str] = []
        self.changed = False
        self.new_watermark: Optional[str] = None


def compute_sync(
    text: str,
    *,
    directory: Optional[str],
    state: Optional[Any] = None,
) -> SyncResult:
    """Compute the sync result for ``text``. Pure: returns new text + assigned ids + errors."""
    res = SyncResult()

    # Preflight with the linter's parser and refuse on any structural error EXCEPT the presence of
    # unassigned E-NEW leaves (which is exactly what we are here to fix).
    doc = LINT.parse(text, state=state)
    status = doc.meta_fields.get("Status", "")
    # Refuse structural change once execution has begun or approval is granted (Section 6.1).
    if status in ("approved", "auto-approved"):
        res.errors.append(
            f"refusing sync: Status is '{status}'; use the amendment/re-review workflow"
        )
        return res
    # Any non-initial execution/validation state means execution has begun -> refuse.
    for lf in doc.exec_leaves:
        if lf.kind == "E" and (
            lf.checked or lf.fields.get("Execution state", "pending") != "pending"
        ):
            res.errors.append(
                f"refusing sync: execution has begun ({lf.ident} is not pending); use amendment/re-review"
            )
            return res
    for lf in doc.valid_leaves:
        if lf.kind == "V" and (
            lf.checked
            or lf.fields.get("Result", "pending") != "pending"
            or lf.fields.get("Observed evidence", "").strip()
        ):
            res.errors.append(
                f"refusing sync: validation has begun ({lf.ident}); use amendment/re-review"
            )
            return res

    # Watermark preflight.
    wm_raw = doc.meta_fields.get(S.META_WATERMARK)
    if wm_raw is None:
        res.errors.append("refusing sync: metadata is missing 'Highest E allocated'")
        return res
    try:
        watermark = int(wm_raw)
    except ValueError:
        res.errors.append("refusing sync: 'Highest E allocated' is not an integer")
        return res
    present = [
        S.suffix_of(lf.ident)
        for lf in doc.exec_leaves
        if lf.kind == "E" and S.suffix_of(lf.ident) is not None
    ]
    werr = S.watermark_error(watermark, [p for p in present if p is not None])
    if werr:
        res.errors.append(f"refusing sync: {werr}")
        return res

    # Locate unassigned leaves in source order; assign from watermark+1.
    lines = text.splitlines()
    next_suffix = watermark + 1
    new_v_rows: List[str] = []
    out: List[str] = []
    in_exec = False
    for raw in lines:
        if raw.startswith("## "):
            in_exec = raw[3:].strip() == S.H_EXECUTION
        if in_exec:
            m = _UNASSIGNED_LEAF_RE.match(raw)
            if m:
                new_id = "E-" + _fmt_suffix(next_suffix)
                out.append(f"- [ ] {new_id}{m.group(1)}")
                res.assigned.append(new_id)
                new_v_rows.append(
                    f"- [ ] V-{_fmt_suffix(next_suffix)} validates {new_id}\n"
                    "  - Required evidence: TODO falsifiable evidence.\n"
                    "  - Observed evidence:\n"
                    "  - Result: pending"
                )
                next_suffix += 1
                continue
        out.append(raw)

    if not res.assigned:
        # Nothing to do; still valid (idempotent no-op).
        res.new_text = text
        res.changed = False
        return res

    res.new_watermark = _fmt_suffix(next_suffix - 1)

    # Insert the new V rows immediately before the approval gate, appended after existing V rows.
    # Find the gate heading; insert new V rows just before its preceding blank line.
    gate_idx = None
    for i, raw in enumerate(out):
        if _GATE_HEADING_RE.match(raw):
            gate_idx = i
            break
    if gate_idx is None:
        res.errors.append(
            "refusing sync: no approval gate heading to anchor validation rows"
        )
        return res
    # Walk back over trailing blank lines before the gate.
    insert_at = gate_idx
    while insert_at - 1 >= 0 and out[insert_at - 1].strip() == "":
        insert_at -= 1
    v_block: List[str] = []
    for row in new_v_rows:
        v_block.append(row)
    out[insert_at:insert_at] = v_block + [""]

    res.new_text = "\n".join(out).rstrip("\n") + "\n"
    res.changed = True
    return res


# The metadata bullets a backfilled `- Id:` may follow, in preference order. `- Author:` is the
# scaffold's own position; `- Status:` and `- Date:` cover legacy plans written before `Author` was
# required, which are exactly the plans a layout migration brings in without an Id.
_ID_ANCHOR_PREFIXES = ("- Author:", "- Status:", "- Date:")


def insert_id_line(text: str, id6: str) -> Optional[str]:
    """Return ``text`` with ``- Id: <id6>`` inserted into its metadata block, or None.

    The line goes directly after the first anchor bullet (see ``_ID_ANCHOR_PREFIXES``) found
    between the H1 and the first H2, so it always lands in the block the linter parses as metadata
    and never in the document body. Returns None when the text already declares an Id or has no
    anchor bullet in that block; the caller then leaves the file untouched.
    """

    if _declared_plan_id(text):
        return None
    lines = text.splitlines(keepends=True)
    # The metadata block: everything before the first H2 (the H1 itself never matches an anchor).
    block: List[int] = []
    for i, line in enumerate(lines):
        if line.startswith("## "):
            break
        block.append(i)
    for prefix in _ID_ANCHOR_PREFIXES:
        # The old format bolded its field names (`- **Status:** reviewed`); legacyfin `75wun-hin58` E-07
        # accepts that spelling of the SAME anchors. The Id line itself is always written plain, the
        # form every reader (`artifact_meta.read_text`, `artifact_meta.parse_metadata_block`) parses.
        bold = "- **" + prefix[2:] + "**"
        for i in block:
            if lines[i].startswith(prefix) or lines[i].startswith(bold):
                if not lines[i].endswith("\n"):
                    lines[i] = lines[i] + "\n"
                lines.insert(i + 1, f"- Id: {id6}\n")
                return "".join(lines)
    return None


def backfill_plan_ids(paths: List[Path], repo_root: Path) -> List[tuple]:
    """Give every plan in ``paths`` that lacks one a fresh, repository-unique ``- Id:``.

    Returns ``[(path, id6), ...]`` for the files actually written. A file that already declares an
    Id, has no metadata anchor, or cannot be read is skipped (never raised on), so one odd file
    cannot stop a bulk migration. Routes each backfill through ``artifact_core.allocate_and_create``
    so ID allocation (honoring ``artifact_ids.issuance_mode``) and ``_atomic_write`` execute
    together under ``artifact_allocation_lock``.
    """

    existing = set(_core.global_artifact_ids(repo_root))
    written: List[tuple] = []
    for p in paths:
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if _declared_plan_id(text):
            continue
        if insert_id_line(text, "000000") is None:
            continue

        def _write_backfill(
            allocated_id: str,
            *,
            plan_path: Path = p,
        ) -> Optional[str]:
            current_text = plan_path.read_text(encoding="utf-8")
            if _declared_plan_id(current_text):
                return None
            new_text = insert_id_line(current_text, allocated_id)
            if new_text is None:
                return None
            _atomic_write(plan_path, new_text)
            return allocated_id

        _allocated_id, wrote_id = _core.allocate_and_create(
            repo_root,
            _write_backfill,
            existing=existing,
            dry_run=False,
        )
        if wrote_id is not None:
            existing.add(wrote_id)
            written.append((p, wrote_id))
    return written


def _backfill_id(
    text: str,
    existing: set,
    *,
    repo_root: Optional[Path] = None,
    hold_lock: bool = False,
) -> tuple[str, Optional[str]]:
    """Insert a `- Id:` line into the metadata block if it lacks one. Returns (new_text, id|None).

    When ``repo_root`` is supplied, allocates the ID via ``artifact_core.allocate_artifact_id`` so
    ``.aw/config/project.json`` ``artifact_ids.issuance_mode`` is honored; otherwise preserves
    pure 2-argument callers via ``artifact_core.generate_id6``.
    """

    if _declared_plan_id(text):
        return text, None
    if insert_id_line(text, "000000") is None:
        return (
            text,
            None,
        )  # no anchor bullet; leave untouched (lint will flag the missing Id)
    if repo_root is not None:
        new_id = _core.allocate_artifact_id(
            repo_root, existing=existing, hold_lock=hold_lock
        )
    else:
        new_id = _core.generate_id6(existing)
    new_text = insert_id_line(text, new_id)
    if new_text is None:
        return text, None
    return new_text, new_id


_TERMINAL_PLAN_DIRS = ("executed", "superseded", "not-executed")


def _is_terminal_plan(path: Path) -> bool:
    """A plan in a terminal directory records finished history and is never rewritten."""

    return LINT._dir_of(path) in _TERMINAL_PLAN_DIRS


def _run_bulk_id_backfill(args: argparse.Namespace, targets: List[str]) -> int:
    """`aw ipd sync <plan> <plan> ...` / `aw ipd sync --all`: backfill missing `- Id:` lines in bulk.

    BULK MODE DOES ONLY THE ID, deliberately. E/V assignment is a per-plan authoring act whose
    result a human reads; a missing Id is mechanical identity, and the case that needs bulk is a
    migrated repo full of legacy plans. Terminal plans (executed/superseded/not-executed) are
    SKIPPED and reported, because an executed plan's record is not rewritten. Preview by default,
    like the single-file form; `--apply` writes. Every mint is checked against the repository-wide id
    set plus the ids minted earlier in the same batch. Never commits.
    """

    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import Change, CommandResult, select_output

    ctx = select_output(args)
    apply = bool(getattr(args, "apply", False))
    paths: List[Path] = []
    missing: List[str] = []
    if getattr(args, "all", False):
        from agent_workflows.project_context import (
            has_stored_records_placement,
            project_records_dir,
            resolve_verb_repo_root,
        )
        from agent_workflows.record_producers import resolve_record_path

        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
        modern_plans = project_records_dir(repo_root) / "plans"
        if has_stored_records_placement(repo_root):
            plans_root = modern_plans
        else:
            plans_root = repo_root / ".aw" / "records" / "plans"
            if not plans_root.is_dir():
                try:
                    plans_root = resolve_record_path(
                        "plans", target_repo=str(repo_root)
                    )
                except Exception:
                    plans_root = modern_plans
        if not plans_root.is_dir():
            print(f"error: no plans tree found under {repo_root}")
            return 2
        paths = sorted(p for p in plans_root.rglob("*.md") if p.name != "README.md")
    for t in targets:
        p = Path(t)
        if p.is_file():
            paths.append(p)
        else:
            missing.append(t)
    if missing:
        print("error: not a file: " + ", ".join(missing))
        return 2
    # De-duplicate, order-stable.
    seen: set = set()
    unique: List[Path] = []
    for p in paths:
        key = p.resolve()
        if key not in seen:
            seen.add(key)
            unique.append(p)
    paths = unique

    skipped_terminal = [p for p in paths if _is_terminal_plan(p)]
    candidates = [p for p in paths if not _is_terminal_plan(p)]
    have_id: List[Path] = []
    no_anchor: List[Path] = []
    todo: List[Path] = []
    for p in candidates:
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            no_anchor.append(p)
            continue
        if _declared_plan_id(text):
            have_id.append(p)
        elif insert_id_line(text, "000000") is None:
            no_anchor.append(p)
        else:
            todo.append(p)

    written: List[tuple] = []
    if apply and todo:
        repo_root = _core.repo_root_of(todo[0])
        written = backfill_plan_ids(todo, Path(repo_root))

    verb = "backfilled" if apply else "would backfill"
    summary = (
        f"{verb} Id in {len(written) if apply else len(todo)} plan(s); "
        f"{len(have_id)} already had one; {len(skipped_terminal)} terminal plan(s) skipped; "
        f"{len(no_anchor)} without a Status/Date/Author line to anchor it"
    )
    if ctx.is_agent or ctx.is_json:
        changes = [
            Change(path=str(p), kind="update", applied=apply, detail=f"Id {i}")
            for p, i in written
        ] or [
            Change(path=str(p), kind="update", applied=False, detail="Id") for p in todo
        ]
        return get_renderer(ctx).emit(
            CommandResult(
                command="ipd sync",
                status="clean" if not no_anchor else "findings",
                exit_code=0 if not no_anchor else 1,
                summary=summary,
                changes=changes,
                verified=True,
                complete=True,
            ),
            ctx,
        )
    if apply:
        for p, i in written:
            print(f"  {i}  {p}")
    else:
        for p in todo:
            print(f"  would add Id  {p}")
    for p in no_anchor:
        print(f"  cannot place Id (no - Status:/- Date:/- Author: line)  {p}")
    print(summary + ("" if apply else " (dry-run; pass --apply)"))
    return 0 if not no_anchor else 1


def run_sync(args: argparse.Namespace) -> int:
    raw = getattr(args, "path", None)
    targets = list(raw) if isinstance(raw, (list, tuple)) else ([raw] if raw else [])
    if getattr(args, "all", False) or len(targets) > 1:
        return _run_bulk_id_backfill(args, targets)
    target = targets[0] if targets else None
    if not target:
        from agent_workflows.renderers import get_renderer
        from agent_workflows.result_types import CommandResult, select_output

        ctx = select_output(args)
        msg = "a FILE is required (or several, or --all)"
        if ctx.is_agent or ctx.is_json:
            return get_renderer(ctx).emit(
                CommandResult(
                    command="ipd sync", status="cannot-run", exit_code=2, summary=msg
                ),
                ctx,
            )
        print(f"error: {msg}")
        return 2
    path = Path(target)
    if not path.is_file():
        print(f"error: not a file: {target}")
        return 2
    apply = bool(getattr(args, "apply", False))
    sync_repo_root = _core.repo_root_of(path)
    id_only_notes: List[str] = []
    watermark_ev: List[Dict[str, Any]] = []
    watermark_ctx: Any = None
    watermark_id6 = ""
    backfilled_id: Optional[str] = None
    res = SyncResult()

    def _prepare_sync(
        src_text: str,
    ) -> tuple[SyncResult, Optional[str], List[str], List[Dict[str, Any]], Any, str]:
        local_id_only_notes: List[str] = []
        local_watermark_ev: List[Dict[str, Any]] = []
        local_watermark_ctx: Any = None
        local_watermark_id6 = ""
        text_after_id, local_backfilled_id = _backfill_id(
            src_text,
            _existing_plan_ids(path) | _core.global_artifact_ids(sync_repo_root),
            repo_root=sync_repo_root,
            hold_lock=False,
        )
        tracked_state, tracked_ctx = LINT._lookup_tracked_state(path)
        local_res = compute_sync(
            text_after_id, directory=LINT._dir_of(path), state=tracked_state
        )
        if local_res.errors and local_backfilled_id is not None:
            local_id_only_notes = [f"E/V sync skipped ({e})" for e in local_res.errors]
            local_res = SyncResult()
            local_res.new_text = text_after_id
            local_res.changed = True
        elif not local_res.errors and local_res.new_watermark is not None:
            from agent_workflows import artifact_meta as _meta

            wm_repo_root = _core.repo_root_of(path.parent)
            local_watermark_ev = [
                {
                    "op": "set",
                    "fields": {"highest_e_allocated": local_res.new_watermark},
                }
            ]
            local_watermark_ctx = tracked_ctx or _meta.legacy_context(wm_repo_root)
            local_watermark_id6 = (
                getattr(tracked_state, "id6", None)
                if tracked_state is not None
                and not getattr(tracked_state, "id_derived", False)
                else None
            ) or _meta.file_id6(path)
            _meta.append(
                local_watermark_id6,
                local_watermark_ev,
                dry_run=True,
                project_context=local_watermark_ctx,
                actor={"tool": "aw ipd sync"},
            )
        return (
            local_res,
            local_backfilled_id,
            local_id_only_notes,
            local_watermark_ev,
            local_watermark_ctx,
            local_watermark_id6,
        )

    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        Change,
        CommandResult,
        Diagnostic,
        select_output,
    )

    ctx = select_output(args)
    try:
        initial_text = path.read_text(encoding="utf-8")
        needs_id_backfill = (
            not _declared_plan_id(initial_text)
            and insert_id_line(initial_text, "000000") is not None
        )
        if apply and needs_id_backfill:
            with _core.artifact_allocation_lock(sync_repo_root):
                current_text = path.read_text(encoding="utf-8")
                (
                    res,
                    backfilled_id,
                    id_only_notes,
                    watermark_ev,
                    watermark_ctx,
                    watermark_id6,
                ) = _prepare_sync(current_text)
                if not res.errors and (res.changed or backfilled_id is not None):
                    _atomic_write(path, res.new_text)
                    if watermark_ev:
                        from agent_workflows import artifact_meta as _meta

                        wm_res = _meta.append(
                            watermark_id6,
                            watermark_ev,
                            project_context=watermark_ctx,
                            actor={"tool": "aw ipd sync"},
                        )
                        if not wm_res.get("committed"):
                            raise RuntimeError(
                                str(wm_res.get("error") or "the watermark write failed")
                            )
            wrote_under_lock = not res.errors and (
                res.changed or backfilled_id is not None
            )
        else:
            (
                res,
                backfilled_id,
                id_only_notes,
                watermark_ev,
                watermark_ctx,
                watermark_id6,
            ) = _prepare_sync(initial_text)
            wrote_under_lock = False
    except Exception as exc:
        if ctx.is_agent or ctx.is_json:
            res_cmd = CommandResult(
                command="ipd sync",
                status="cannot-run",
                exit_code=2,
                summary=f"sync failed to run: {exc}",
            )
            return get_renderer(ctx).emit(res_cmd, ctx)
        print(f"error: sync failed to run: {exc}")
        return 2

    if res.errors:
        if ctx.is_agent or ctx.is_json:
            diagnostics = [
                Diagnostic(
                    location=str(path),
                    rule="ipd.sync_error",
                    detail=str(e),
                    severity="error",
                )
                for e in res.errors
            ]
            res_cmd = CommandResult(
                command="ipd sync",
                status="findings",
                exit_code=1,
                summary=f"sync failed with {len(res.errors)} error(s)",
                diagnostics=diagnostics,
            )
            return get_renderer(ctx).emit(res_cmd, ctx)
        for e in res.errors:
            print(e)
        return 1

    if not res.changed and backfilled_id is None:
        if ctx.is_agent or ctx.is_json:
            res_cmd = CommandResult(
                command="ipd sync",
                status="clean",
                exit_code=0,
                summary="no unassigned leaves and Id present; nothing to sync",
                changes=[],
                verified=True,
                complete=True,
            )
            return get_renderer(ctx).emit(res_cmd, ctx)
        print("no unassigned leaves and Id present; nothing to sync")
        return 0

    if not apply:
        parts = []
        if backfilled_id is not None:
            parts.append(f"Id {backfilled_id}")
        if res.assigned:
            parts.append(", ".join(res.assigned))
        parts.extend(id_only_notes)
        if ctx.is_agent or ctx.is_json:
            res_cmd = CommandResult(
                command="ipd sync",
                status="clean",
                exit_code=0,
                summary=f"would assign: {'; '.join(parts)}",
                changes=[
                    Change(
                        path=str(path),
                        kind="update",
                        applied=False,
                        detail="; ".join(parts),
                    )
                ],
                verified=True,
                complete=True,
            )
            return get_renderer(ctx).emit(res_cmd, ctx)
        print(
            "--- would assign: {0} (dry-run; pass --apply) ---".format("; ".join(parts))
        )
        return 0

    if not wrote_under_lock:
        try:
            _atomic_write(path, res.new_text)
            if watermark_ev:
                from agent_workflows import artifact_meta as _meta

                wm_res = _meta.append(
                    watermark_id6,
                    watermark_ev,
                    project_context=watermark_ctx,
                    actor={"tool": "aw ipd sync"},
                )
                if not wm_res.get("committed"):
                    raise RuntimeError(
                        str(wm_res.get("error") or "the watermark write failed")
                    )
        except Exception as exc:
            if ctx.is_agent or ctx.is_json:
                res_cmd = CommandResult(
                    command="ipd sync",
                    status="cannot-run",
                    exit_code=2,
                    summary=f"sync write failed: {exc}",
                )
                return get_renderer(ctx).emit(res_cmd, ctx)
            print(f"error: sync write failed: {exc}")
            return 2

    done = []
    if backfilled_id is not None:
        done.append(f"backfilled Id {backfilled_id}")
    if res.assigned:
        done.append("assigned {0}; watermark advanced".format(", ".join(res.assigned)))
    done.extend(id_only_notes)

    if ctx.is_agent or ctx.is_json:
        res_cmd = CommandResult(
            command="ipd sync",
            status="clean",
            exit_code=0,
            summary="; ".join(done) if done else "synced",
            changes=[
                Change(
                    path=str(path), kind="update", applied=True, detail="; ".join(done)
                )
            ],
            verified=True,
            complete=True,
        )
        return get_renderer(ctx).emit(res_cmd, ctx)

    print("; ".join(done) if done else "synced")
    return 0

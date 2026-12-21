"""Quick-pipeline admission evaluator (spec `96kuv-bif43` Section 3.2; plan `90bof-xow27` E-03).

The single authority for the MECHANICAL admission rules a plan must satisfy to take the quick
pipeline. Section 3.2 lists nine rules; rules 1 to 8 are mechanical and live here, while rule 9
(the reviewer rates the plan `simple`) is a judgement this module never makes.

Two entry points share one set of rule checks:

- :func:`evaluate_creation_admission` checks the rules a creation verb can decide from the
  declared ``scope_paths`` alone (rules 4, 5, 6, 8), before any plan text exists.
- :func:`evaluate_plan_admission` checks all eight mechanical rules against a plan's current
  text, metadata state, and open questions, so a plan edited after creation is re-judged.

Every violation names its rule number and, where one exists, the offending path, and both entry
points report EVERY violation rather than stopping at the first.

PURE AND READ-ONLY. Nothing here writes a file, changes ``review_depth``, or sets ``approved``:
admission decides only whether the quick pipeline may be used (`96kuv-bif43 R-04`, `R-07`). The
module imports no runner module and no ``ipd_lint`` at module level, so ``ipd_lint`` can import it
without a cycle.
"""

from __future__ import annotations

import os
from pathlib import Path
import re
from typing import (
    Any,
    Iterable,
    List,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from agent_workflows import ipd_schema as _schema
from agent_workflows import plan_readiness as _readiness
from agent_workflows.config import normalize_repo_relative_path

QUICK_MAX_E_ITEMS = 2
QUICK_MAX_TASK_GROUPS = 1
QUICK_MAX_SCOPE_PATHS = 3

#: Characters that make a ``scope_paths`` entry a glob or pathspec rather than a literal path.
GLOB_METACHARACTERS: Tuple[str, ...] = ("*", "?", "[", "]")
#: A leading ``:`` introduces git pathspec magic (for example ``:(glob)``).
PATHSPEC_MAGIC_PREFIX = ":"

RULE_ORCHESTRATOR = 1
RULE_BLOCKING_QUESTION = 2
RULE_ATTENDED = 3
RULE_SPEC_FILE = 4
RULE_EXCLUDED_PATH = 5
RULE_SCOPE_MISSING = 6
RULE_ITEM_COUNT = 7
RULE_PATH_COUNT = 8

#: One-line rule names, used in violation messages and lint advisories.
RULE_NAMES: Mapping[int, str] = {
    RULE_ORCHESTRATOR: "orchestrator exclusion",
    RULE_BLOCKING_QUESTION: "open blocking question",
    RULE_ATTENDED: "attended execution required",
    RULE_SPEC_FILE: "spec modification",
    RULE_EXCLUDED_PATH: "guarded code",
    RULE_SCOPE_MISSING: "explicit scope paths",
    RULE_ITEM_COUNT: "strict item count",
    RULE_PATH_COUNT: "strict path count",
}

ScopeValue = Union[str, Sequence[str], None]


class AdmissionViolation(NamedTuple):
    """One failed admission rule. ``path`` is the offending scope entry, or ``None``."""

    rule: int
    message: str
    path: Optional[str] = None

    @property
    def rule_name(self) -> str:
        return RULE_NAMES.get(self.rule, "unknown rule")


class AdmissionResult(NamedTuple):
    """The admission verdict: ``admitted`` is True exactly when ``violations`` is empty."""

    admitted: bool
    violations: Tuple[AdmissionViolation, ...]


def _result(violations: Iterable[AdmissionViolation]) -> AdmissionResult:
    vs = tuple(violations)
    return AdmissionResult(not vs, vs)


def normalize_path(raw: str, *, keep_trailing_slash: bool = False) -> str:
    """Normalize ``raw`` to a repo-relative POSIX path (``\\`` to ``/``, ``./`` stripped, normpath)."""
    return normalize_repo_relative_path(raw, keep_trailing_slash=keep_trailing_slash)


def _scope_entries(scope_paths: ScopeValue) -> Optional[List[str]]:
    """Split a ``scope_paths`` value into stripped entries, or ``None`` when it is absent."""
    if scope_paths is None:
        return None
    if isinstance(scope_paths, str):
        items: Iterable[Any] = scope_paths.split(",")
    else:
        items = scope_paths
    return [str(item).strip() for item in items]


def _is_excluded(norm: str, excluded: Sequence[str]) -> Optional[str]:
    """Return the ``excluded_paths`` entry ``norm`` collides with, or ``None``.

    An entry ending in ``/`` matches every path under that directory (and the directory itself);
    any other entry matches that exact path. A scope entry that is itself a directory containing an
    excluded path also collides, because such an entry authorizes edits to the guarded file.
    """
    bare = norm.rstrip("/")
    for ex in excluded:
        if ex.endswith("/"):
            ex_dir = ex.rstrip("/")
            if (
                bare == ex_dir
                or bare.startswith(ex_dir + "/")
                or ex_dir.startswith(bare + "/")
            ):
                return ex
        elif bare == ex or ex.startswith(bare + "/"):
            return ex
    return None


def _scope_violations(
    scope_paths: ScopeValue, excluded_paths: Sequence[str]
) -> List[AdmissionViolation]:
    """Rules 4, 5, 6, and 8, which depend only on the declared ``scope_paths``."""
    entries = _scope_entries(scope_paths)
    if entries is None or not [e for e in entries if e]:
        return [
            AdmissionViolation(
                RULE_SCOPE_MISSING,
                "scope_paths is missing or empty; declare the paths to change",
            )
        ]
    if _schema.is_todo_scope_placeholder(scope_paths) or any(
        _schema.is_todo_scope_placeholder(e) for e in entries
    ):
        return [
            AdmissionViolation(
                RULE_SCOPE_MISSING, "scope_paths is still the scaffold TODO placeholder"
            )
        ]
    if any(e == _schema.SCOPE_PATHS_GRANDFATHERED for e in entries):
        return [
            AdmissionViolation(
                RULE_SCOPE_MISSING,
                "scope_paths is 'grandfathered', which leaves the change unbounded",
                _schema.SCOPE_PATHS_GRANDFATHERED,
            )
        ]

    excluded = tuple(
        n
        for n in (normalize_path(e, keep_trailing_slash=True) for e in excluded_paths)
        if n
    )
    violations: List[AdmissionViolation] = []
    distinct: List[str] = []
    for raw in entries:
        if not raw:
            violations.append(
                AdmissionViolation(
                    RULE_PATH_COUNT, "scope_paths contains an empty entry", raw
                )
            )
            continue
        if raw.startswith(PATHSPEC_MAGIC_PREFIX) or any(
            c in raw for c in GLOB_METACHARACTERS
        ):
            violations.append(
                AdmissionViolation(
                    RULE_PATH_COUNT,
                    f"scope entry {raw!r} is a glob or pathspec, not a literal path",
                    raw,
                )
            )
            continue
        # Validate the RAW entry before normalizing, so `a/../b` cannot be collapsed past the
        # parent-traversal refusal.
        err = _schema._scope_path_entry_error(raw)
        if err is not None:
            violations.append(
                AdmissionViolation(
                    RULE_PATH_COUNT, f"scope entry is not a legal path: {err}", raw
                )
            )
            continue
        norm = normalize_path(raw, keep_trailing_slash=True)
        if not norm:
            violations.append(
                AdmissionViolation(
                    RULE_PATH_COUNT, f"scope entry {raw!r} names no path", raw
                )
            )
            continue
        if norm.rstrip("/") not in [d.rstrip("/") for d in distinct]:
            distinct.append(norm)
        if norm.rstrip("/").endswith(".spec.md"):
            violations.append(
                AdmissionViolation(
                    RULE_SPEC_FILE, f"scope entry {raw!r} modifies a specification", raw
                )
            )
        hit = _is_excluded(norm, excluded)
        if hit is not None:
            violations.append(
                AdmissionViolation(
                    RULE_EXCLUDED_PATH,
                    f"scope entry {raw!r} touches quickpipe.excluded_paths entry {hit!r}",
                    raw,
                )
            )
    if len(distinct) > QUICK_MAX_SCOPE_PATHS:
        violations.append(
            AdmissionViolation(
                RULE_PATH_COUNT,
                f"scope_paths declares {len(distinct)} distinct paths; the quick pipeline allows "
                f"at most {QUICK_MAX_SCOPE_PATHS}",
            )
        )
    return violations


def evaluate_creation_admission(
    scope_paths: ScopeValue, excluded_paths: Sequence[str] = ()
) -> AdmissionResult:
    """Check the creation-time rules (4, 5, 6, 8) against declared ``scope_paths``.

    ``scope_paths`` may be a comma-separated string or a sequence of entries (for example
    ``state.fields["scope_paths"]`` or repeated CLI flags). Pure.
    """
    return _result(_scope_violations(scope_paths, excluded_paths))


_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_E_LEAF_RE = re.compile(r"^- \[[ xX]\] E-[0-9]{2,}\b")
_H3_RE = re.compile(r"^###\s+(.+?)\s*$")


def _count_items(plan_text: str) -> Tuple[int, int]:
    """Count ``E-*`` leaves and ``### Task group`` headings in the execution checklist.

    Fenced code blocks, indented code, and block quotes are skipped, matching the linter's
    structural view, so an example quoted inside a plan is not counted.
    """
    e_count = 0
    groups = 0
    in_exec = False
    fence: Optional[str] = None
    for line in (plan_text or "").splitlines():
        m = _FENCE_RE.match(line)
        if fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        if (
            line.startswith("\t")
            or line.startswith("    ")
            or line.lstrip().startswith(">")
        ):
            continue
        if line.startswith("## "):
            in_exec = line[3:].strip() == _schema.H_EXECUTION
            continue
        if not in_exec:
            continue
        mh = _H3_RE.match(line)
        if mh:
            if mh.group(1).strip().lower().startswith("task group"):
                groups += 1
            continue
        if _E_LEAF_RE.match(line):
            e_count += 1
    return e_count, groups


def _blocking_from_entries(open_questions: Sequence[Mapping[str, Any]]) -> List[str]:
    """Unresolved blocking question ids across unified ``v2`` and legacy dicts, fail-closed.

    Mirrors ``plan_readiness.unresolved_blocking_questions`` without its I/O: a ``v2`` entry is
    blocking when ``Blocking`` is ``yes`` and ``Status`` is not ``resolved``; a legacy entry whose
    ``Blocking`` or ``Status`` is missing or unrecognized also counts as blocking, and a ``v2``
    entry supersedes a legacy entry with the same id.
    """
    v2_ids = {
        str(oq.get("id") or "").strip()
        for oq in open_questions
        if oq.get("format") == "v2" and str(oq.get("id") or "").strip()
    }
    out: List[str] = []
    for oq in open_questions:
        qid = str(oq.get("id") or "OQ").strip() or "OQ"
        blocking = str(oq.get("Blocking") or "").strip().lower()
        status = str(oq.get("Status") or "").strip().lower()
        if oq.get("format") == "v2":
            if blocking == "yes" and status != "resolved":
                out.append(qid)
            continue
        if qid in v2_ids:
            continue
        if (
            not blocking
            or not status
            or blocking not in _schema.OQ_BLOCKING_VALUES
            or (blocking == "yes" and status != "resolved")
        ):
            out.append(qid)
    return out


def _field(state: Optional[Any], doc: Optional[Any], key: str, bullet: str) -> Any:
    """Read one metadata value from ``state.fields`` first, then ``doc.meta_fields``."""
    if state is not None:
        fields = getattr(state, "fields", None) or {}
        if key in fields and fields[key] is not None:
            return fields[key]
    if doc is not None:
        meta = getattr(doc, "meta_fields", None) or {}
        if bullet in meta:
            return meta[bullet]
    return None


def evaluate_plan_admission(
    plan_text: str,
    *,
    state: Optional[Any] = None,
    excluded_paths: Sequence[str] = (),
    open_questions: Optional[Sequence[Mapping[str, Any]]] = None,
    doc: Optional[Any] = None,
) -> AdmissionResult:
    """Check all eight mechanical rules of spec `96kuv-bif43` Section 3.2 against a plan.

    ``state`` is an ``artifact_meta.State``; ``doc`` is an ``ipd_lint.ParsedDoc``. When neither is
    given, the plan's own metadata region is read with ``artifact_meta.read_text``. When
    ``open_questions`` (unified ``v2`` + legacy dicts) is ``None``, blocking questions are read from
    the plan text with ``plan_readiness.has_unresolved_blocking_question``, which fails closed.
    Pure apart from that in-memory parse.
    """
    if state is None and doc is None:
        from agent_workflows import artifact_meta as _meta

        state = _meta.read_text(plan_text or "", record_type="ipd")

    violations: List[AdmissionViolation] = []

    role = str(_field(state, doc, "plan_role", "Kind") or "").strip().lower()
    if role == "orchestrator":
        violations.append(
            AdmissionViolation(
                RULE_ORCHESTRATOR, "the plan is an orchestrator, not a child plan"
            )
        )

    if open_questions is not None:
        blocking_ids = _blocking_from_entries(open_questions)
        if blocking_ids:
            violations.append(
                AdmissionViolation(
                    RULE_BLOCKING_QUESTION,
                    "unresolved blocking open question(s): " + ", ".join(blocking_ids),
                )
            )
    elif _readiness.has_unresolved_blocking_question(plan_text or ""):
        violations.append(
            AdmissionViolation(
                RULE_BLOCKING_QUESTION,
                "the plan has an unresolved blocking open question",
            )
        )

    attended = (
        str(_field(state, doc, "attended", _schema.META_ATTENDED) or "").strip().lower()
    )
    if attended == "required":
        violations.append(
            AdmissionViolation(RULE_ATTENDED, "the plan declares Attended: required")
        )

    scope = _field(state, doc, "scope_paths", _schema.META_SCOPE_PATHS)
    violations.extend(_scope_violations(scope, excluded_paths))

    if doc is not None:
        e_count = sum(1 for lf in doc.exec_leaves if getattr(lf, "kind", "") == "E")
        groups = int(getattr(doc, "exec_task_groups", 0) or 0)
    else:
        e_count, groups = _count_items(plan_text)
    if e_count > QUICK_MAX_E_ITEMS:
        violations.append(
            AdmissionViolation(
                RULE_ITEM_COUNT,
                f"the plan has {e_count} E-* items; the quick pipeline allows at most "
                f"{QUICK_MAX_E_ITEMS}",
            )
        )
    if groups > QUICK_MAX_TASK_GROUPS:
        violations.append(
            AdmissionViolation(
                RULE_ITEM_COUNT,
                f"the plan has {groups} task groups; the quick pipeline allows at most "
                f"{QUICK_MAX_TASK_GROUPS}",
            )
        )

    violations.sort(key=lambda v: v.rule)
    return _result(violations)


class QuickQualification(NamedTuple):
    """Runner-side qualification verdict for Part 2 quick-pipeline auto-approval."""

    qualified: bool
    reasons: Tuple[str, ...]


def qualifies_for_quick_auto_approval(
    repo_root: Union[str, "os.PathLike[str]"],
    plan_path: Union[str, "os.PathLike[str]"],
    *,
    state: Optional[Any] = None,
) -> QuickQualification:
    """Return whether a plan currently qualifies for Part 2 quick-pipeline auto-approval.

    Read-only and fail-closed (spec ``96kuv-bif43`` R-03, R-04, R-05, R-08; plan ``21wid-qam78``
    E-01). Requires ALL of the following on the plan's CURRENT text and authoritative metadata:

    1. ``pipeline == "quick"`` (from ``state.fields["pipeline"]``),
    2. recorded ``review_depth == "simple"`` (from ``state.fields["review_depth"]``),
    3. ``plan_readiness.is_plan_review_approved(plan_path)`` is ``True``, and
    4. ``evaluate_plan_admission`` passes all eight mechanical Section 3.2 rules (including
       ``format: v2`` metadata-log blocking open questions via ``open_questions.unified_open_questions``).

    Never mutates ``review_depth``, workflow history, review records, or plan status.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import artifact_naming as _naming
    from agent_workflows import config as _config
    from agent_workflows import open_questions as _oq

    try:
        repo = Path(repo_root)
        plan = Path(plan_path)
        if not plan.is_absolute() and not plan.exists():
            candidate = repo / plan
            if candidate.exists():
                plan = candidate
        plan_text = plan.read_text(encoding="utf-8")
    except Exception as exc:
        return QuickQualification(False, (f"plan file is unreadable: {exc}",))

    id6: Optional[str] = None
    if state is not None:
        raw_id = getattr(state, "id6", None) or (
            getattr(state, "fields", None) or {}
        ).get("id")
        if raw_id:
            id6 = str(raw_id).strip() or None
    if not id6:
        try:
            id6 = _meta.read_mirror_id6(plan_text)
        except Exception:
            id6 = None
    if not id6:
        parts = _naming.identity_parts(plan.name)
        if parts is not None:
            id6 = parts[3]

    if state is None:
        try:
            ctx = _meta.legacy_context(repo)
            records_root = Path(ctx.logical_roots["records"])
        except Exception as exc:
            return QuickQualification(
                False, (f"repository metadata context could not be resolved: {exc}",)
            )
        has_meta_log = bool(id6 and (records_root / "meta" / f"{id6}.jsonl").is_file())
        if has_meta_log and id6 is not None:
            try:
                with _meta.ephemeral_if_uninitialized():
                    state = _meta.read(id6, project_context=ctx)
            except Exception as exc:
                return QuickQualification(
                    False,
                    (f"authoritative metadata log for {id6} could not be read: {exc}",),
                )
        else:
            try:
                state = _meta.read_text(plan_text, record_type="ipd")
            except Exception as exc:
                return QuickQualification(
                    False, (f"plan metadata could not be read: {exc}",)
                )

    try:
        oqs = _oq.unified_open_questions(repo, plan, plan_text, artifact_id=id6)
    except Exception as exc:
        return QuickQualification(
            False, (f"open questions could not be evaluated: {exc}",)
        )

    reasons: List[str] = []
    fields = getattr(state, "fields", None) or {}

    pipeline = str(fields.get("pipeline") or "").strip().lower()
    if pipeline != "quick":
        reasons.append(
            f"pipeline is {pipeline!r}; quick auto-approval requires pipeline 'quick'"
        )

    review_depth = str(fields.get("review_depth") or "").strip().lower()
    if review_depth != "simple":
        reasons.append(
            f"review_depth is {review_depth!r}; quick auto-approval requires recorded "
            f"review_depth 'simple'"
        )

    try:
        readiness_ok = bool(_readiness.is_plan_review_approved(plan))
    except Exception as exc:
        reasons.append(f"review readiness check failed: {exc}")
    else:
        if not readiness_ok:
            reasons.append(
                "review readiness is not approved (must be attested go or go-pending-approval)"
            )

    try:
        excluded = _config.quickpipe_excluded_paths(repo)
        admission = evaluate_plan_admission(
            plan_text,
            state=state,
            excluded_paths=excluded,
            open_questions=oqs,
        )
    except Exception as exc:
        reasons.append(f"Section 3.2 admission check failed: {exc}")
    else:
        if not admission.admitted:
            for violation in admission.violations:
                reasons.append(
                    f"rule {violation.rule} ({violation.rule_name}): {violation.message}"
                )

    return QuickQualification(not reasons, tuple(reasons))

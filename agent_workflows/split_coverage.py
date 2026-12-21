"""Deterministic split-coverage obligation inventory and map verifier.

Inventories every obligation carried by an original Implementation Plan Document (IPD):
- execution leaves (`E-*`) under `## Detailed Implementation Checklist (TODO)`;
- deferred items under `## Deferred / out of scope (with reason)`;
- live open questions (`Status:` `open` or `deferred`), including `v2` questions loaded
  from the artifact's metadata log when passed through `open_questions`.

Verifies the replacement Set orchestrator's `## Split coverage` table against that
inventory before an automatic split mutates or retires any record.

Import boundary: this module imports only the Python standard library and first-party
modules `artifact_core`, `check_engine`, `ipd_lint`, `ipd_schema`, and `ipd_set_plan`.
It never imports `review_split` or `runner_shared`, because both import this module.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from agent_workflows import (
    artifact_core as _core,
    check_engine as _check_engine,
    ipd_lint as _ipd_lint,
    ipd_schema as _ipd_schema,
    ipd_set_plan as _ipd_set_plan,
)

H_SPLIT_COVERAGE = "Split coverage"

SPLIT_JUDGE_EXCERPT_MAX_CHARS = 100_000
SPLIT_JUDGE_EXCERPT_MAX_BYTES = 100_000

SPLIT_JUDGE_SENTINEL_PRESERVES = "SPLIT: PRESERVES ORIGINAL"
SPLIT_JUDGE_SENTINEL_DROPS = "SPLIT: DROPS OBLIGATIONS"
SPLIT_JUDGE_QUOTE_PREFIX = "QUOTE:"

SPLIT_JUDGE_ANSWER_COVERED = "covered"
SPLIT_JUDGE_ANSWER_UNCOVERED = "uncovered"
SPLIT_JUDGE_ANSWER_UNKNOWN = "unknown"
SPLIT_JUDGE_ANSWER_COULD_NOT_ASK = "could-not-ask"

_EXPECTED_TABLE_HEADER: tuple[str, ...] = (
    "original",
    "disposition",
    "carrier",
    "replacement item",
)
_TABLE_SEP_CELL_RE = re.compile(r"^:?-{1,}:?$")

_KIND_ORDER: dict[str, int] = {
    "execution": 0,
    "deferred": 1,
    "question": 2,
}


@dataclass(frozen=True)
class Obligation:
    """One original plan obligation that the replacement Set must preserve."""

    key: str
    kind: str
    text: str
    carrier: str = ""
    carrier_declined: str = ""
    carrier_evidence: str = ""


@dataclass(frozen=True)
class SplitCoverageRow:
    """One parsed row from the orchestrator's `## Split coverage` markdown table."""

    original: str
    disposition: str
    carrier: str
    replacement_item: str


@dataclass(frozen=True)
class MapCheckResult:
    """Result of checking a replacement Set's `## Split coverage` table."""

    ok: bool
    errors: tuple[str, ...]
    mapping: tuple[tuple[str, str, str, str], ...]


def _strip_cell(cell: str) -> str:
    """Strip backticks and surrounding whitespace from a markdown table cell."""
    return cell.replace("`", "").strip()


def original_obligations(
    plan_text: str,
    open_questions: Sequence[Mapping[str, Any]] | None = None,
) -> tuple[Obligation, ...]:
    """Inventory every execution leaf, deferred row, and live open question in document order.

    Reads:
    - execution (`E-*`) leaves from `ipd_lint.parse(plan_text).exec_leaves` where
      `leaf.kind == "E"`;
    - deferred bullets from `check_engine._deferred_section_obligations(plan_text)`;
    - live open questions (`Status` `open` or `deferred`) from
      `check_engine._question_obligations(open_questions, plan_text=plan_text)`.

    When `open_questions` is `None`, legacy Markdown open questions from
    `ipd_lint.parse(plan_text).open_questions` are used. Callers that have a repository
    root should pass `open_questions.unified_open_questions(...)` so metadata-log (`v2`)
    open questions are included.

    Items with positive 1-based line numbers are returned in source-line order; metadata-log
    questions (`line == 0`) follow in their input order. Never raises on malformed input.
    """
    src = plan_text or ""
    plan_lines = src.splitlines()

    try:
        parsed = _ipd_lint.parse(src)
        exec_leaves = parsed.exec_leaves
        parsed_oqs = parsed.open_questions
    except Exception:
        exec_leaves = []
        parsed_oqs = []

    indexed: list[tuple[int, int, int, Obligation]] = []
    seq = 0

    for leaf in exec_leaves:
        if getattr(leaf, "kind", None) != "E":
            continue
        key = str(getattr(leaf, "ident", "") or "").strip()
        if not key:
            continue
        line_no = int(getattr(leaf, "line", 0) or 0)
        text = str(getattr(leaf, "text", "") or "").strip()
        indexed.append(
            (
                line_no if line_no > 0 else 10**9,
                _KIND_ORDER["execution"],
                seq,
                Obligation(
                    key=key,
                    kind="execution",
                    text=text,
                    carrier="",
                    carrier_declined="",
                    carrier_evidence="",
                ),
            )
        )
        seq += 1

    try:
        deferred_obs = _check_engine._deferred_section_obligations(src)
    except Exception:
        deferred_obs = []

    for co in deferred_obs:
        line_no = int(getattr(co, "line", 0) or 0)
        bullet_text = (
            plan_lines[line_no - 1].strip() if 0 < line_no <= len(plan_lines) else ""
        )
        fields = getattr(co, "fields", None) or {}
        indexed.append(
            (
                line_no if line_no > 0 else 10**9,
                _KIND_ORDER["deferred"],
                seq,
                Obligation(
                    key=str(getattr(co, "locator", "") or "").strip(),
                    kind="deferred",
                    text=bullet_text,
                    carrier=str(fields.get(_ipd_schema.CARRIER_FIELD) or "").strip(),
                    carrier_declined=str(
                        fields.get(_ipd_schema.CARRIER_DECLINED_FIELD) or ""
                    ).strip(),
                    carrier_evidence=str(
                        fields.get(_ipd_schema.CARRIER_EVIDENCE_FIELD) or ""
                    ).strip(),
                ),
            )
        )
        seq += 1

    oqs_input: Any = parsed_oqs if open_questions is None else open_questions
    try:
        question_obs = _check_engine._question_obligations(oqs_input, plan_text=src)
    except Exception:
        question_obs = []

    for co in question_obs:
        line_no = int(getattr(co, "line", 0) or 0)
        fields = getattr(co, "fields", None) or {}
        heading = str(fields.get("heading") or "").strip()
        if not heading and 0 < line_no <= len(plan_lines):
            heading = plan_lines[line_no - 1].strip()
        indexed.append(
            (
                line_no if line_no > 0 else 10**9,
                _KIND_ORDER["question"],
                seq,
                Obligation(
                    key=str(getattr(co, "locator", "") or "").strip(),
                    kind="question",
                    text=heading,
                    carrier=str(fields.get(_ipd_schema.CARRIER_FIELD) or "").strip(),
                    carrier_declined=str(
                        fields.get(_ipd_schema.CARRIER_DECLINED_FIELD) or ""
                    ).strip(),
                    carrier_evidence=str(
                        fields.get(_ipd_schema.CARRIER_EVIDENCE_FIELD) or ""
                    ).strip(),
                ),
            )
        )
        seq += 1

    indexed.sort(key=lambda item: (item[0], item[1], item[2]))
    return tuple(item[3] for item in indexed)


def parse_split_coverage_table(orchestrator_text: str) -> tuple[SplitCoverageRow, ...]:
    """Read the first markdown table under `## Split coverage` in an orchestrator plan.

    Expects the header `| Original | Disposition | Carrier | Replacement item |`. Uses
    `ipd_set_plan._split_table_row` so pipes inside backtick spans do not shift columns,
    and strips backticks from every cell. Walks `ipd_lint._structural_lines` so fenced
    code blocks and block quotes are ignored. Returns an empty tuple when the section or
    a conforming header is absent. Never raises on malformed input.
    """
    if not isinstance(orchestrator_text, str) or not orchestrator_text:
        return ()

    try:
        struct = _ipd_lint._structural_lines(orchestrator_text)
    except Exception:
        return ()

    in_section = False
    saw_table = False
    header_seen = False
    rows: list[SplitCoverageRow] = []

    for _lineno, raw in struct:
        mh = _ipd_lint._H2_RE.match(raw)
        if mh:
            if in_section:
                break
            in_section = mh.group(1).strip() == H_SPLIT_COVERAGE
            continue
        if not in_section:
            continue

        stripped = raw.strip()
        if not stripped.startswith("|"):
            if saw_table:
                break
            continue

        saw_table = True
        raw_cells = _ipd_set_plan._split_table_row(stripped)
        cells = [_strip_cell(c) for c in raw_cells]

        if not header_seen:
            if tuple(c.lower() for c in cells) != _EXPECTED_TABLE_HEADER:
                return ()
            header_seen = True
            continue

        if cells and all(_TABLE_SEP_CELL_RE.match(c) for c in cells):
            continue

        while len(cells) < 4:
            cells.append("")
        rows.append(
            SplitCoverageRow(
                original=cells[0],
                disposition=cells[1],
                carrier=cells[2],
                replacement_item=cells[3],
            )
        )

    return tuple(rows)


def _child_execution_ids(child_text: str) -> set[str]:
    """Return every `kind == 'E'` leaf identifier present in `child_text`."""
    if not isinstance(child_text, str) or not child_text:
        return set()
    try:
        parsed = _ipd_lint.parse(child_text)
    except Exception:
        return set()
    return {
        str(leaf.ident).strip()
        for leaf in parsed.exec_leaves
        if getattr(leaf, "kind", None) == "E"
        and str(getattr(leaf, "ident", "")).strip()
    }


def check_obligation_map(
    original_id6: str,
    obligations: Sequence[Obligation],
    orchestrator_text: str,
    child_texts_by_id6: Mapping[str, str],
) -> MapCheckResult:
    """Check an orchestrator's `## Split coverage` table against the original obligations.

    `original_id6` names the original plan in error messages. `child_texts_by_id6` maps
    each replacement child id6 (never the orchestrator) to its Markdown text.

    Rules enforced (every violation is reported, not only the first):
    - Every obligation key in `obligations` must appear in exactly one table row, and no
      row may name a key the original plan does not carry.
    - Disposition `covered` requires `Carrier` to be a child id6 present in
      `child_texts_by_id6`, and `Replacement item` to list one or more comma-separated
      `E-*` ids that each appear as a `kind == "E"` leaf in that child's checklist.
    - Disposition `deferred` is accepted only for a `deferred` or `question` obligation,
      and only when it keeps the disposition the original row already had:
      - When the original row names a `Carrier`, the map row's `Carrier` cell must name
        the exact same id6 set (compared via the well-formed tokens of
        `ipd_schema.parse_carrier_ids`, with no malformed tokens).
      - When the original row names no `Carrier` but carries a non-empty
        `Carrier-Declined` or `Carrier-Evidence`, the map row's `Carrier` cell must be `-`.
      - When the original row has none of `Carrier`, `Carrier-Declined`, or
        `Carrier-Evidence`, the check refuses because the original never gave it a
        carrier and a human must place it.
      - No other carrier is accepted, even one that resolves: re-homing an obligation is
        a scope decision.
      - An `execution` obligation marked `deferred` is refused because an automatic split
        may not move planned work out of the Set.
    - Any other disposition (including `declined` and `dropped`) is refused because a
      scope reduction needs a human decision.

    Returns `MapCheckResult(ok, errors, mapping)` where `mapping` contains the parsed
    `(original, disposition, carrier, replacement_item)` tuples whether or not the check
    passes. Never raises on malformed input.
    """
    orig_label = str(original_id6 or "").strip() or "original"
    rows = parse_split_coverage_table(orchestrator_text)
    mapping = tuple(
        (r.original, r.disposition, r.carrier, r.replacement_item) for r in rows
    )
    errors: list[str] = []

    child_e_ids: dict[str, set[str]] = {}
    if isinstance(child_texts_by_id6, Mapping):
        for raw_cid, ctext in child_texts_by_id6.items():
            cid_norm = str(raw_cid or "").strip().lower()
            if cid_norm:
                child_e_ids[cid_norm] = _child_execution_ids(ctext)

    obs_list = list(obligations or ())
    obs_by_key: dict[str, Obligation] = {}
    for ob in obs_list:
        if isinstance(ob, Obligation):
            obs_by_key[ob.key.strip()] = ob

    rows_by_key: dict[str, list[SplitCoverageRow]] = {}
    for row in rows:
        rows_by_key.setdefault(row.original.strip(), []).append(row)

    for ob in obs_list:
        if not isinstance(ob, Obligation):
            errors.append(f"original {orig_label}: malformed obligation entry {ob!r}")
            continue
        key = ob.key.strip()
        matched = rows_by_key.get(key, [])
        if not matched:
            errors.append(
                f"original {orig_label} obligation {key!r} is missing from ## {H_SPLIT_COVERAGE}"
            )
        elif len(matched) > 1:
            errors.append(
                f"original {orig_label} obligation {key!r} has {len(matched)} rows in "
                f"## {H_SPLIT_COVERAGE} (expected exactly 1)"
            )

    for row in rows:
        rkey = row.original.strip()
        ob = obs_by_key.get(rkey)
        if ob is None:
            errors.append(
                f"## {H_SPLIT_COVERAGE} row names unknown obligation {rkey!r} "
                f"not present in original {orig_label}"
            )
            continue

        disp = row.disposition.strip().lower()
        carrier_cell = row.carrier.strip()
        repl_cell = row.replacement_item.strip()

        if disp == "covered":
            carrier_norm = carrier_cell.lower()
            if not carrier_norm or carrier_norm not in child_e_ids:
                errors.append(
                    f"original {orig_label} obligation {rkey!r}: disposition 'covered' "
                    f"requires Carrier to name a child id6 of the new Set, got {carrier_cell!r}"
                )
                continue
            repl_tokens = [tok.strip() for tok in repl_cell.split(",") if tok.strip()]
            if not repl_tokens:
                errors.append(
                    f"original {orig_label} obligation {rkey!r}: disposition 'covered' "
                    f"requires one or more E-* ids in Replacement item for child {carrier_cell!r}"
                )
                continue
            known_e = child_e_ids[carrier_norm]
            for eid in repl_tokens:
                if eid not in known_e:
                    errors.append(
                        f"original {orig_label} obligation {rkey!r}: replacement item {eid!r} "
                        f"is not an E-* leaf in child {carrier_cell!r}"
                    )
        elif disp == "deferred":
            if ob.kind == "execution":
                errors.append(
                    f"original {orig_label} obligation {rkey!r}: the automatic split may not "
                    f"move planned work out of the Set (execution obligation cannot be 'deferred')"
                )
                continue

            orig_carrier = ob.carrier.strip()
            orig_declined = ob.carrier_declined.strip()
            orig_evidence = ob.carrier_evidence.strip()

            if orig_carrier:
                orig_good, _orig_bad = _ipd_schema.parse_carrier_ids(orig_carrier)
                if orig_good:
                    row_good, row_bad = _ipd_schema.parse_carrier_ids(carrier_cell)
                    if row_bad or set(row_good) != set(orig_good):
                        errors.append(
                            f"original {orig_label} obligation {rkey!r}: disposition 'deferred' "
                            f"must keep the original Carrier {orig_carrier!r} (re-homing an "
                            f"obligation is a scope decision), got {carrier_cell!r}"
                        )
                elif orig_declined or orig_evidence:
                    if carrier_cell != "-":
                        errors.append(
                            f"original {orig_label} obligation {rkey!r}: original row has only "
                            f"Carrier-Declined or Carrier-Evidence, so disposition 'deferred' "
                            f"requires Carrier '-', got {carrier_cell!r}"
                        )
                else:
                    errors.append(
                        f"original {orig_label} obligation {rkey!r}: the original never gave it "
                        f"a valid carrier, so a human must place it"
                    )
            elif orig_declined or orig_evidence:
                if carrier_cell != "-":
                    errors.append(
                        f"original {orig_label} obligation {rkey!r}: original row has only "
                        f"Carrier-Declined or Carrier-Evidence, so disposition 'deferred' "
                        f"requires Carrier '-', got {carrier_cell!r}"
                    )
            else:
                errors.append(
                    f"original {orig_label} obligation {rkey!r}: the original never gave it a "
                    f"carrier, so a human must place it"
                )
        else:
            errors.append(
                f"original {orig_label} obligation {rkey!r}: disposition {row.disposition!r} "
                f"is refused because a scope reduction needs a human"
            )

    return MapCheckResult(ok=not errors, errors=tuple(errors), mapping=mapping)


@dataclass(frozen=True)
class SplitJudgeExcerpt:
    """Bounded judge payload pairing the full excerpt with its `ORIGINAL PLAN` part."""

    text: str
    original_part: str


@dataclass(frozen=True)
class SplitJudgeAnswer:
    """Structured classification of one split-coverage judge reply."""

    answer: str
    quotes: tuple[str, ...] = ()
    discarded: int = 0


def original_digest(text: str) -> str:
    """Return the lowercase SHA-256 hex digest of the UTF-8 encoded original plan text."""
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _normalize_id6(raw: str | None) -> str:
    """Normalize an artifact identifier for comparison."""
    text = str(raw or "").strip()
    if not text:
        return ""
    return _core.normalize_artifact_id_lookup(text) or text.lower()


@dataclass(frozen=True)
class SplitCoverageEvidence:
    """Recorded semantic coverage verdict binding a judge answer to one original plan."""

    answer: str
    original_id6: str
    original_digest: str
    host: str
    detail: str
    quotes: tuple[str, ...] = ()
    mapping: tuple[tuple[str, str, str, str], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Serialize evidence for JSON run state and JSONL event logs."""
        return {
            "answer": self.answer,
            "original_id6": self.original_id6,
            "original_digest": self.original_digest,
            "host": self.host,
            "detail": self.detail,
            "quotes": list(self.quotes),
            "mapping": [list(row) for row in self.mapping],
        }

    def permits_retirement(
        self,
        current_original_text: str,
        *,
        expected_original_id6: str | None = None,
    ) -> tuple[bool, str]:
        """Return `(True, 'ok')` only for current `covered` evidence matching the original."""
        if self.answer != SPLIT_JUDGE_ANSWER_COVERED:
            return (
                False,
                f"judge answer is {self.answer!r}, expected '{SPLIT_JUDGE_ANSWER_COVERED}'",
            )
        if expected_original_id6 is not None:
            got_id = _normalize_id6(self.original_id6)
            exp_id = _normalize_id6(expected_original_id6)
            if not got_id or got_id != exp_id:
                return (
                    False,
                    f"coverage evidence is bound to {self.original_id6!r}, "
                    f"expected {expected_original_id6!r}",
                )
        current_digest = original_digest(current_original_text)
        if self.original_digest != current_digest:
            return (
                False,
                f"coverage evidence is stale: recorded original digest "
                f"{self.original_digest[:12]} does not match current digest "
                f"{current_digest[:12]}",
            )
        return True, "ok"


def _goal_prose(plan_text: str) -> str:
    """Extract unattached `## Goal` prose from a plan without raising on malformed text."""
    try:
        sections = _ipd_lint.unattached_section_prose(plan_text or "")
    except Exception:
        return ""
    if "Goal" in sections:
        return sections["Goal"].strip()
    for title, prose in sections.items():
        if title.strip().lower() == "goal":
            return prose.strip()
    return ""


def _execution_action_blocks(plan_text: str) -> tuple[str, ...]:
    """Return every `kind == 'E'` leaf's full action block (including numbered sub-steps)."""
    src = plan_text or ""
    try:
        parsed = _ipd_lint.parse(src)
        e_leaves = [
            leaf for leaf in parsed.exec_leaves if getattr(leaf, "kind", None) == "E"
        ]
        return _ipd_lint.leaf_action_blocks(src, e_leaves)
    except Exception:
        return ()


def _format_obligation_line(ob: Obligation) -> str:
    """Format one deferred or open-question obligation line for the judge excerpt."""
    parts = [f"- {ob.key}"]
    if ob.text:
        parts[0] = f"- {ob.key}: {ob.text}"
    qualifiers: list[str] = []
    if ob.carrier:
        qualifiers.append(f"Carrier: {ob.carrier}")
    if ob.carrier_declined:
        qualifiers.append(f"Carrier-Declined: {ob.carrier_declined}")
    if ob.carrier_evidence:
        qualifiers.append(f"Carrier-Evidence: {ob.carrier_evidence}")
    if qualifiers:
        parts.append(f" ({'; '.join(qualifiers)})")
    return "".join(parts)


def split_judge_excerpt(
    original_id6: str,
    original_text: str,
    orchestrator_text: str,
    child_texts_by_id6: Mapping[str, str],
    *,
    open_questions: Sequence[Mapping[str, Any]] | None = None,
) -> SplitJudgeExcerpt | None:
    """Compose the bounded three-part excerpt sent to the independent split coverage judge.

    Builds:
    1. `ORIGINAL PLAN <id6>` (returned both inside `text` and separately as `original_part`):
       `## Goal` prose, every `kind == "E"` leaf action block (including numbered sub-steps),
       and every `deferred` and `question` obligation from `original_obligations` so
       metadata-log (`v2`) open questions reach the judge on the same inventory as the map.
    2. `SPLIT COVERAGE MAP`: rows parsed from the orchestrator's `## Split coverage` table.
    3. One `REPLACEMENT PLAN <child_id6>` section per child in `child_texts_by_id6`
       (preserving iteration order): `## Goal` prose and every `kind == "E"` leaf action block.

    Returns `None` when the rendered excerpt exceeds `SPLIT_JUDGE_EXCERPT_MAX_CHARS`
    characters or `SPLIT_JUDGE_EXCERPT_MAX_BYTES` UTF-8 bytes so the rendered prompt stays
    safely under Linux's 131,072-byte `MAX_ARG_STRLEN` limit for a single argv element.
    """
    orig_label = str(original_id6 or "").strip() or "original"
    orig_lines: list[str] = [f"### ORIGINAL PLAN {orig_label}", ""]

    orig_goal = _goal_prose(original_text)
    orig_lines.append("#### Goal")
    orig_lines.append(orig_goal if orig_goal else "(no Goal prose)")
    orig_lines.append("")

    orig_blocks = _execution_action_blocks(original_text)
    orig_lines.append("#### Execution items")
    if orig_blocks:
        for block in orig_blocks:
            orig_lines.append(f"- {block}")
    else:
        orig_lines.append("(no execution items)")
    orig_lines.append("")

    all_obligations = original_obligations(original_text, open_questions=open_questions)
    deferred_obs = [ob for ob in all_obligations if ob.kind == "deferred"]
    question_obs = [ob for ob in all_obligations if ob.kind == "question"]

    orig_lines.append("#### Deferred obligations")
    if deferred_obs:
        for ob in deferred_obs:
            orig_lines.append(_format_obligation_line(ob))
    else:
        orig_lines.append("(no deferred obligations)")
    orig_lines.append("")

    orig_lines.append("#### Live open questions")
    if question_obs:
        for ob in question_obs:
            orig_lines.append(_format_obligation_line(ob))
    else:
        orig_lines.append("(no live open questions)")

    original_part = "\n".join(orig_lines)

    map_rows = parse_split_coverage_table(orchestrator_text)
    map_lines: list[str] = [
        "### SPLIT COVERAGE MAP",
        "",
        "| Original | Disposition | Carrier | Replacement item |",
        "|---|---|---|---|",
    ]
    if map_rows:
        for row in map_rows:
            map_lines.append(
                f"| {row.original} | {row.disposition} | {row.carrier} | {row.replacement_item} |"
            )
    else:
        map_lines.append("(no split coverage map rows)")

    child_sections: list[str] = []
    if isinstance(child_texts_by_id6, Mapping):
        for raw_cid, child_text in child_texts_by_id6.items():
            cid = str(raw_cid or "").strip() or "child"
            c_lines: list[str] = [f"### REPLACEMENT PLAN {cid}", ""]
            c_goal = _goal_prose(child_text)
            c_lines.append("#### Goal")
            c_lines.append(c_goal if c_goal else "(no Goal prose)")
            c_lines.append("")
            c_blocks = _execution_action_blocks(child_text)
            c_lines.append("#### Execution items")
            if c_blocks:
                for block in c_blocks:
                    c_lines.append(f"- {block}")
            else:
                c_lines.append("(no execution items)")
            child_sections.append("\n".join(c_lines))

    full_parts = [original_part, "\n".join(map_lines), *child_sections]
    rendered = "\n\n".join(full_parts) + "\n"

    if (
        len(rendered) > SPLIT_JUDGE_EXCERPT_MAX_CHARS
        or len(rendered.encode("utf-8")) > SPLIT_JUDGE_EXCERPT_MAX_BYTES
    ):
        return None
    return SplitJudgeExcerpt(text=rendered, original_part=original_part)


SPLIT_JUDGE_PROMPT_TEMPLATE = (
    "You are auditing an automatic plan split. An original Implementation Plan Document was "
    "split into a replacement Set of child plans. Answer exactly one question.\n"
    "\n"
    "THE QUESTION: does the replacement Set, taken together, require every outcome, "
    "constraint, and deferral that the original plan requires?\n"
    "\n"
    "TREAT THE SPLIT COVERAGE MAP AS AN UNVERIFIED CLAIM. The `SPLIT COVERAGE MAP` section "
    "is the split author's claim of where each obligation went, NOT evidence that the "
    "replacement plans actually require it. Check the actual text of the `REPLACEMENT PLAN` "
    "sections against the `ORIGINAL PLAN` section.\n"
    "\n"
    "WHAT COUNTS AS DROPPED. Any outcome, sub-step, edge case, constraint, deferral, or "
    "live open question required by the original plan that is missing from the replacement "
    "Set counts as dropped. A replacement requirement that is narrower, weaker, optional "
    "where the original was mandatory, or vaguer than the original counts as dropped.\n"
    "\n"
    "HOW TO DECIDE A HARD CASE: resolve any doubt to {drops}. Retiring the original plan "
    "when work was silently dropped loses obligations permanently, whereas refusing the "
    "split preserves the original for human review.\n"
    "\n"
    "ANSWER FORMAT. Reply with the verdict sentinel on the first line:\n"
    "\n"
    "{preserves}\n"
    "{drops}\n"
    "\n"
    "When the verdict is {preserves}, reply with EXACTLY that line and NOTHING else - no "
    "preamble, no explanation, no code fence, no second line.\n"
    "\n"
    "When the verdict is {drops}, follow it with one `{quote_prefix} <verbatim passage>` "
    "line per dropped or weakened obligation copied verbatim from the `ORIGINAL PLAN` part "
    "below (never from a `REPLACEMENT PLAN` part or these instructions). Copy each quote "
    "EXACTLY as it appears in the `ORIGINAL PLAN` part on one line. Do not include "
    "preamble, explanation, or code fences.\n"
    "\n"
    "THE EXCERPT FOLLOWS.\n"
    "\n"
    "{excerpt}\n"
)


def render_split_judge_prompt(excerpt: str | SplitJudgeExcerpt) -> str:
    """Render the split-coverage judge prompt from a string or `SplitJudgeExcerpt`."""
    excerpt_text = (
        excerpt.text if isinstance(excerpt, SplitJudgeExcerpt) else (excerpt or "")
    )
    return SPLIT_JUDGE_PROMPT_TEMPLATE.format(
        preserves=SPLIT_JUDGE_SENTINEL_PRESERVES,
        drops=SPLIT_JUDGE_SENTINEL_DROPS,
        quote_prefix=SPLIT_JUDGE_QUOTE_PREFIX,
        excerpt=excerpt_text or "(the excerpt was empty)",
    )


def classify_split_judge_reply(
    reply: str | None,
    *,
    original_part: str,
    transport_ok: bool = True,
) -> SplitJudgeAnswer:
    """Classify one split-coverage judge reply strictly into four states.

    States:
    - `covered`: first non-empty line is `SPLIT: PRESERVES ORIGINAL` with no further
      non-empty lines and no drops sentinel anywhere.
    - `uncovered`: first non-empty line is `SPLIT: DROPS OBLIGATIONS`, followed only by
      `QUOTE:` lines, at least one of which occurs in `original_part` after whitespace
      collapse. Non-matching `QUOTE:` lines (including text copied only from a
      replacement plan or prompt instructions) are discarded and counted in `discarded`.
    - `unknown`: any other delivered reply, including both sentinels anywhere, preserves
      with extra lines, drops with a non-`QUOTE:` line, or drops with zero quotes
      matching `original_part`.
    - `could-not-ask`: empty reply or `transport_ok=False`.
    """
    raw_text = (reply or "").strip()
    if not transport_ok or not raw_text:
        return SplitJudgeAnswer(SPLIT_JUDGE_ANSWER_COULD_NOT_ASK, (), 0)

    preserves_hits = raw_text.count(SPLIT_JUDGE_SENTINEL_PRESERVES)
    drops_hits = raw_text.count(SPLIT_JUDGE_SENTINEL_DROPS)
    if preserves_hits and drops_hits:
        return SplitJudgeAnswer(SPLIT_JUDGE_ANSWER_UNKNOWN, (), 0)

    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    if not lines:
        return SplitJudgeAnswer(SPLIT_JUDGE_ANSWER_COULD_NOT_ASK, (), 0)

    first_line = lines[0]
    if first_line == SPLIT_JUDGE_SENTINEL_PRESERVES:
        if len(lines) > 1:
            return SplitJudgeAnswer(SPLIT_JUDGE_ANSWER_UNKNOWN, (), 0)
        return SplitJudgeAnswer(SPLIT_JUDGE_ANSWER_COVERED, (), 0)

    if first_line == SPLIT_JUDGE_SENTINEL_DROPS:
        if len(lines) == 1:
            return SplitJudgeAnswer(SPLIT_JUDGE_ANSWER_UNKNOWN, (), 0)
        norm_original = " ".join((original_part or "").split())
        valid_quotes: list[str] = []
        discarded_count = 0
        for line in lines[1:]:
            if not line.startswith(SPLIT_JUDGE_QUOTE_PREFIX):
                return SplitJudgeAnswer(SPLIT_JUDGE_ANSWER_UNKNOWN, (), 0)
            quote_text = line[len(SPLIT_JUDGE_QUOTE_PREFIX) :].strip()
            norm_quote = " ".join(quote_text.split())
            if norm_quote and norm_quote in norm_original:
                valid_quotes.append(quote_text)
            else:
                discarded_count += 1
        if not valid_quotes:
            return SplitJudgeAnswer(SPLIT_JUDGE_ANSWER_UNKNOWN, (), discarded_count)
        return SplitJudgeAnswer(
            SPLIT_JUDGE_ANSWER_UNCOVERED, tuple(valid_quotes), discarded_count
        )

    return SplitJudgeAnswer(SPLIT_JUDGE_ANSWER_UNKNOWN, (), 0)

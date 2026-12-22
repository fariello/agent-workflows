"""Tests for agent_workflows.check_engine (awcheck Order 01): the unified check engine core.

MOST OF THIS FILE IS TABLE-DRIVEN, because most of it was one shape repeated: write a small records
tree into a temp repo, call one check function, assert one rule id fired (or that none did). That is a
(fixture -> rule id) table, which is the natural shape for a RULE ENGINE.

THE RULE IDS ARE LOAD-BEARING AND ARE ASSERTED EXACTLY, never as "a finding appeared". Users read
them in `aw check` output, CI greps them, and `aw attention` routes on them, so a renumbering or a
rule splitting in two is a BREAKING CHANGE that must fail here. Rows therefore pin the exact rule
SET, and several rows additionally pin the DETAIL, because a finding that fires without naming the
two files involved cannot be acted on. The ids are written as LITERAL STRINGS rather than read back
from `RULE_REGISTRY`, since a constant and the reported id move together and a renumbering would be
invisible.

WHAT WAS A CLASS PER SUBJECT IS NOW A COLUMN WHERE THE SUBJECT IS A MODE: the `legacy=True` flag, the
`include_retired=True` flag, the `names_only=True` flag, the record TYPE, and the file's DIRECTORY all
appear as columns, because in every case the property worth stating is that the SAME tree gets a
DIFFERENT answer in a different mode, which no single-mode test can express.

ROWS ASSERT THE EXACT RULE SET RATHER THAN AN EMPTY DRIFT LIST where the fixture legitimately trips
an unrelated rule (a `draft` plan with no placeholders trips the advisory
`check.ipd-draft-ready-to-review`, and a status-less spec trips two `attention.*` rules). Asserting
emptiness there would couple every row to every unrelated rule in the engine.

Tests that are NOT rows carry a one-line docstring saying why they stay separate. The recurring
reasons: the claim is about the REGISTRY rather than about any tree; the subject is a single helper
predicate rather than a check; or the fixture is one tree that must be checked through FOUR different
entry points at once, which is the claim itself.
"""

from __future__ import annotations

import collections
import contextlib
import json
import shutil
import tempfile
import unittest
from collections.abc import Iterator
from pathlib import Path

from agent_workflows import attention_contract, check_engine as ce, ipd_lint

import pytest
from tests.record_builder import RecordBuilder
from tests.support import run_cli_inproc


NONCONFORMANT = "check.name-nonconformant"
ID6_COLLISION = "check.id6-collision"
SETID_COLLISION = "check.setid-collision"
IDENTITY_SLOT = "check.id6-identity-slot"
SETID_LEN_WARN = "check.setid-length-warn"
SETID_LEN_ERROR = "check.setid-length-error"
IDENTITY_ABSENT = "check.identity-absent-from-name"
TYPE_UNSUPPORTED = "check.type-unsupported"
COLLISIONS_NOT_CHECKED = "check.collisions-not-checked"
DRAFT_READY = "check.ipd-draft-ready-to-review"
MISSING_STATUS = "attention.missing-status"
HISTORY_MISSING = "attention.history-missing"
LIFECYCLE_PLACEMENT = "check.lifecycle-placement-conflict"
IPD_LINT_DIAGNOSTIC = "check.ipd-lint-diagnostic"

PLANS = ".aw/records/plans/pending"
SPECS = ".aw/records/specs"
WALK = ".aw/records/walkthroughs"


def _plan_spec(id6, setid="demo", desc=None, status="approved"):
    """Return a writer callable that materializes a conformant log-format IPD at `(root, rel)`."""
    setline = f"{setid} ({desc})" if desc else setid
    gated = status in ("reviewed", "approved", "auto-approved")
    events: list[dict] = []
    if gated:
        events.append(
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "review_depth": "standard",
                "reviewer": "fixture",
            }
        )
    fields: dict = {
        "title": "check_engine fixture",
        "created_day": "2026-01-01",
        "plan_role": "child",
        "status": status,
        "set": setline,
        "order": 1,
        "scope_paths": "x.py",
        "item_dependencies": "none",
        "highest_e_allocated": "01",
        "priority": "medium",
        "work_kind": "chore",
        "author": "fixture",
    }
    if status == "approved":
        fields["approval"] = "2026-01-01, recorded via aw ipd set"
    if gated:
        fields["readiness"] = "go-pending-approval"
    body = (
        "# IPD: check_engine fixture\n\n"
        "## Concern\n\na check_engine fixture\n\n"
        "## Scope\n\na check_engine fixture\n\n"
        "## Goal\n\nx\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 do it.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n- none\n\n"
        "## Findings\n\n"
        "| Id | Severity | Area | What | Evidence |\n|---|---|---|---|---|\n"
        "| F-1 | LOW | x | y | z |\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. do it\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "- nothing deferred.\n  - Carrier-Declined: a fixture has no obligations.\n\n"
        "## Scope check\n\n- Over-scope: none\n- Under-scope: none\n\n"
        "## Required tests / validation\n\nthe suite\n\n"
        "## Spec / documentation sync\n\nnone\n\n"
        "## Open questions\n\nnone\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: paste it\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n- Cohesion rationale: not required\n"
    )

    def _write(root: Path, rel: str) -> Path:
        meta_p = root / ".aw" / "records" / "meta" / f"{id6}.jsonl"
        if meta_p.exists():
            # Duplicate-id collision fixture: log already belongs to the first file,
            # so write a v2 YAML mirror + body directly for the colliding copy.
            from agent_workflows import artifact_meta as _meta

            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(
                _meta.render_in_file_mirror(id6, "ipd", status) + "\n" + body,
                encoding="utf-8",
            )
            return p
        return RecordBuilder(root).materialize(
            "ipd",
            id6=id6,
            fields=fields,
            body=body,
            destination=rel,
            events=events or None,
        )

    return _write


def _plan_text(id6, setid="demo", desc=None, status="approved"):
    """Alias returning a log-format plan materializer for `_tree`."""
    return _plan_spec(id6, setid=setid, desc=desc, status=status)


def _spec_text(id6, setid="demo", desc=None, status="draft"):
    setline = f"{setid} ({desc})" if desc else setid

    def _write(root: Path, rel: str) -> Path:
        meta_p = root / ".aw" / "records" / "meta" / f"{id6}.jsonl"
        if meta_p.exists():
            from agent_workflows import artifact_meta as _meta

            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(
                _meta.render_in_file_mirror(id6, "spec", status)
                + "\n# Spec: demo\n\n## Body\n\nx\n",
                encoding="utf-8",
            )
            return p
        return RecordBuilder(root).materialize(
            "spec",
            id6=id6,
            fields={
                "title": "demo",
                "status": status,
                "set": setline,
                "created_day": "2026-01-01",
            },
            body="# Spec: demo\n\n## Body\n\nx\n",
            destination=rel,
        )

    return _write


def _walk_text(id6=None, setid=None):
    def _write(root: Path, rel: str) -> Path:
        if not id6:
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("# Walkthrough\n\n## Summary\n\nx\n", encoding="utf-8")
            return p
        fields: dict = {"created_day": "2026-01-01"}
        if setid:
            fields["set"] = setid
        return RecordBuilder(root).materialize(
            "walkthrough",
            id6=id6,
            fields=fields,
            body="# Walkthrough\n\n## Summary\n\nx\n",
            destination=rel,
        )

    return _write


def _populate_tree(root: Path, files, *, stamp_schema: bool = True) -> Path:
    if stamp_schema:
        cfg = root / ".aw" / "config"
        cfg.mkdir(parents=True, exist_ok=True)
        (cfg / "project.json").write_text(
            json.dumps({"schema_version": 2, "metadata_schema": 2}),
            encoding="utf-8",
        )
    for rel, content in files:
        if callable(content):
            content(root, rel)
        else:
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
    return root


@contextlib.contextmanager
def _tree(files, *, stamp_schema: bool = True) -> Iterator[Path]:
    """Materialize `[(relative path, writer_or_text)]` into a fresh temp repo and remove it on exit."""
    with tempfile.TemporaryDirectory() as td:
        yield _populate_tree(Path(td), files, stamp_schema=stamp_schema)


def _rules(drift):
    return sorted(d.rule for d in drift)


def _counts(drift):
    return (
        repr(dict(collections.Counter(d.rule for d in drift))) if drift else "nothing"
    )


@pytest.mark.core
class NameGrammarTests(unittest.TestCase):
    """Which filenames `check_names` accepts, per record type and per `legacy` mode.

    ONE table replaces three tests (`test_check_names_flags_bad_name`,
    `test_legacy_flag_allows_legacy_name`, `test_current_name_ok`). All three wrote one file and
    asked `check_names` whether it conformed, differing only in the filename shape and the `legacy`
    flag, so both are columns.

    THE `legacy` FLAG IS A COLUMN AND THAT IS THE WHOLE REASON THIS IS ONE TABLE: the flag's purpose
    is that the SAME filename is refused without it and accepted with it, so both answers for one
    input must be asserted together. The old test did this for exactly one filename shape; here every
    row is checked in BOTH modes, which is what turns "the flag works on this file" into "the flag
    widens the grammar by exactly the legacy forms". Two rows are load-bearing in the other
    direction: junk is refused in BOTH modes, so `legacy=True` is a WIDENING and not an off switch.

    Why the table beats the three: one naming authority decides every row, the grammar is a closed set
    of accepted shapes (`YYYYMMDD-<setid>-NN-<id6>-<slug>` current, `YYYYMMDD-HHMM-NN-<slug>` legacy,
    hyphenated-date legacy), and the realistic regression is a grammar change that reclassifies
    SEVERAL shapes at once. Three tests report that as three unrelated failures; the table reports one
    naming every shape that moved.

    The conformant rows are in the same table because a checker that flagged every file would satisfy
    both flagging rows on its own, and one that flagged nothing would satisfy every clean row.
    """

    #: (case, record type, filename, file text, rules expected WITHOUT `legacy`, rules expected WITH
    #: `legacy=True`, why this row exists)
    NAMES = (
        (
            "the current id6-slot plan grammar",
            "plans",
            "20260101-demo-01-aaa111-ok.ipd.md",
            _plan_text("aaa111"),
            (),
            (),
            "THE CANONICAL SHAPE every new plan is born with (`aw ipd scaffold` derives it). It must "
            "be clean in BOTH modes; every flagging row below is vacuous while this one is broken, "
            "because a checker that rejects everything satisfies all of them",
        ),
        (
            "a legacy YYYYMMDD-HHMM-NN-<slug> plan name",
            "plans",
            "20260101-1357-01-assess-bugs.ipd.md",
            RecordBuilder().plan(
                id6="97huf-for50", status="draft", body="## Goal\n\nx", text_only=True
            ),
            (),
            (),
            "PRE-CUTOVER NAMES ARE GRANDFATHERED, so this must be clean WITHOUT the flag too. That "
            "is the surprising half and the reason the row exists: `legacy=True` is not what makes "
            "an HHMM name acceptable, the grammar itself admits it, and a change that started "
            "flagging these would light up a large part of the real tree at once",
        ),
        (
            "a legacy YYYYMMDD-HHMM-NN-<slug> spec name",
            "specs",
            "20260101-1200-01-x.spec.md",
            RecordBuilder().spec(
                title="x",
                status="draft",
                history=["- 2026-01-01 note (human): x"],
                text_only=True,
            ),
            (),
            (),
            "THE TYPE IS A COLUMN: specs carry the id6 in the filename GOING FORWARD while "
            "pre-cutover spec names stay valid, so the grandfathering must hold for specs and not "
            "only for plans. One row per type is what would localise a per-type grammar regression",
        ),
        (
            "a hyphenated-date legacy plan name",
            "plans",
            "2026-01-01-old-hyphenated.md",
            RecordBuilder().plan(
                id6="aaa111", status="draft", body="## Goal\n\nx", text_only=True
            ),
            (NONCONFORMANT,),
            (),
            "THE ROW THE `legacy` FLAG EXISTS FOR, and the only one that differs between the two "
            "modes: `parse_name` RECOGNIZES this form while `is_conformant` refuses it, so it is "
            "flagged by default and accepted under `--legacy`. That asymmetry is the flag's entire "
            "definition and cannot be stated by a single-mode row",
        ),
        (
            "a plan filename matching no grammar at all",
            "plans",
            "not-a-grammar.md",
            RecordBuilder().plan(
                title="bad",
                id6="bbb222",
                status="draft",
                body="## Goal\n\nx",
                text_only=True,
            ),
            (NONCONFORMANT,),
            (NONCONFORMANT,),
            "JUNK IS REFUSED IN BOTH MODES, which is what makes `legacy=True` a WIDENING rather than "
            "an off switch. Without this row the flag could disable name checking entirely and the "
            "row above would still pass",
        ),
        (
            "a spec filename matching no grammar at all",
            "specs",
            "junk.spec.md",
            RecordBuilder().spec(
                title="x",
                status="draft",
                history=["- 2026-01-01 note (human): x"],
                text_only=True,
            ),
            (NONCONFORMANT,),
            (NONCONFORMANT,),
            "the per-type twin of the row above, so `--legacy` is shown not to be an off switch for "
            "specs either. Keeping both types here is what states that the flag's meaning is "
            "uniform across the tree",
        ),
    )

    def test_each_filename_shape_is_judged_the_same_way_in_both_modes(self):
        wrong = []
        for case, rtype, name, text, strict, lenient, why in self.NAMES:
            directory = {"plans": PLANS, "specs": SPECS}[rtype]
            with _tree([(f"{directory}/{name}", text)]) as root:
                problems = []
                for mode, expected, kwargs in (
                    ("default", strict, {}),
                    ("legacy=True", lenient, {"legacy": True}),
                ):
                    drift = [
                        d
                        for d in ce.check_names(root, rtype, **kwargs)
                        if name in d.location
                    ]
                    if _rules(drift) != sorted(expected):
                        problems.append(
                            f"[{mode}] expected {sorted(expected)!r}, got {_counts(drift)}"
                        )
            if problems:
                wrong.append(
                    f"  {case} (type={rtype}, name={name!r}):\n"
                    + "".join(f"    - {p}\n" for p in problems)
                    + f"    this row exists because: {why}"
                )
        self.assertEqual(
            wrong,
            [],
            f"`check_names` judged {len(wrong)} of {len(self.NAMES)} filename shapes wrongly. ONE "
            "naming authority decides every row and each row is asked in BOTH modes, so read the "
            "grouping: all three GRANDFATHERED rows flagging at once means the legacy grammar was "
            "dropped and a large part of the real tree now reports nonconformant; the two JUNK rows "
            "going clean under `legacy=True` means the flag became an off switch instead of a "
            "widening; a per-type row failing alone means one type's grammar changed. FIX: "
            "`check.name-nonconformant` is a published rule id that CI greps, so if a grammar change "
            f"is intended, update these rows deliberately rather than relaxing the assertion.\n"
            + "\n".join(wrong),
        )

    def test_check_names_does_not_drop_diagnostics_when_normalizer_is_unavailable(self):
        """`check_names` validates through `artifact_naming` directly and never drops diagnostics
        when `resolve_source_root` or `_load_normalizer` cannot locate `normalize_plan_names.py`."""
        from unittest import mock

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg_dir = root / ".aw" / "config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "metadata_schema": 2,
                        "cutovers": {"spec_id6": "2026-09-10"},
                    }
                ),
                encoding="utf-8",
            )
            plans_dir = root / PLANS
            plans_dir.mkdir(parents=True)
            _plan_text("aaa111")(root, f"{PLANS}/20260101-demo-01-aaa111-ok.ipd.md")
            (plans_dir / "2026-01-01-old-hyphenated.md").write_text(
                RecordBuilder().plan(
                    id6="ccc333", status="draft", body="## Goal\n\nx", text_only=True
                ),
                encoding="utf-8",
            )
            (plans_dir / "not-a-grammar.md").write_text(
                RecordBuilder().plan(
                    title="bad",
                    id6="bbb222",
                    status="draft",
                    body="## Goal\n\nx",
                    text_only=True,
                ),
                encoding="utf-8",
            )
            specs_dir = root / SPECS
            specs_dir.mkdir(parents=True)
            (specs_dir / "20260828-1200-01-pre.spec.md").write_text(
                RecordBuilder().spec(status="draft", text_only=True), encoding="utf-8"
            )
            (specs_dir / "20260910-1200-01-post.spec.md").write_text(
                RecordBuilder().spec(status="draft", text_only=True), encoding="utf-8"
            )

            faults = (
                (
                    "resolve_source_root raises SystemExit",
                    lambda: mock.patch(
                        "agent_workflows.engine.resolve_source_root",
                        side_effect=SystemExit("missing"),
                    ),
                ),
                (
                    "_load_normalizer returns None",
                    lambda: mock.patch.object(
                        ce, "_load_normalizer", return_value=None
                    ),
                ),
            )
            for label, patch_factory in faults:
                with self.subTest(fault=label), patch_factory():
                    default_plan_drift = ce.check_names(root, "plans")
                    default_plan_bad = sorted(
                        Path(item.location).name for item in default_plan_drift
                    )
                    self.assertEqual(
                        default_plan_bad,
                        ["2026-01-01-old-hyphenated.md", "not-a-grammar.md"],
                    )
                    self.assertEqual(
                        [item.rule for item in default_plan_drift],
                        [NONCONFORMANT, NONCONFORMANT],
                    )

                    legacy_plan_drift = ce.check_names(root, "plans", legacy=True)
                    self.assertEqual(
                        [Path(item.location).name for item in legacy_plan_drift],
                        ["not-a-grammar.md"],
                    )
                    self.assertEqual(
                        [item.rule for item in legacy_plan_drift],
                        [NONCONFORMANT],
                    )

                    for legacy_flag in (False, True):
                        spec_drift = ce.check_names(root, "specs", legacy=legacy_flag)
                        self.assertEqual(
                            [Path(item.location).name for item in spec_drift],
                            ["20260910-1200-01-post.spec.md"],
                        )
                        self.assertEqual(
                            [item.rule for item in spec_drift],
                            [NONCONFORMANT],
                        )

    def test_cli_check_plans_names_flags_bad_name_when_source_root_unavailable(self):
        """`aw check plans names --agent` still exits 1 with `check.name-nonconformant` when
        `engine.resolve_source_root` raises `SystemExit`."""
        import io
        from contextlib import redirect_stdout
        from unittest import mock

        from agent_workflows import cli

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg_dir = root / ".aw" / "config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "project.json").write_text(
                json.dumps({"schema_version": 2, "metadata_schema": 2}),
                encoding="utf-8",
            )
            bad = root / PLANS / "not-a-grammar.md"
            bad.parent.mkdir(parents=True)
            bad.write_text(
                RecordBuilder().plan(
                    title="bad",
                    id6="bbb222",
                    status="draft",
                    body="## Goal\n\nx",
                    text_only=True,
                ),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with (
                mock.patch(
                    "agent_workflows.engine.resolve_source_root",
                    side_effect=SystemExit("missing"),
                ),
                redirect_stdout(buf),
            ):
                rc = cli.main(
                    ["check", "plans", "names", "--agent", "--dir", str(root)]
                )
            self.assertEqual(rc, 1)
            records = [
                json.loads(line) for line in buf.getvalue().splitlines() if line.strip()
            ]
            result_records = [r for r in records if r.get("kind") == "result"]
            self.assertEqual(len(result_records), 1)
            diagnostics = result_records[0].get("diagnostics", [])
            self.assertTrue(
                any(
                    item.get("rule") == NONCONFORMANT
                    and "not-a-grammar.md" in str(item.get("location", ""))
                    for item in diagnostics
                ),
                f"expected {NONCONFORMANT} for not-a-grammar.md in {diagnostics!r}",
            )


class CollisionTests(unittest.TestCase):
    """The cross-tree uniqueness rules: id6 identity, setid descriptives, and the filename slot.

    ONE table replaces ELEVEN tests spread over two classes (`CollisionTests` and
    `IdentitySlotTests`). Every one wrote one to three small records and asserted which
    `check.*-collision` / `check.id6-identity-slot` findings came back. All three rules are produced
    by a SINGLE pass of `check_collisions` over every supported type, which is why they belong in one
    table: the pass is where the interference between them lives.

    Why the table beats the eleven: two of the rules are keyed on data structures a refactor can
    quietly re-key (`seen_sets` is `(type, setid)` and NOT setid alone; `records` holds every file's
    declared id and slot id6 so the slot rule can tell who OWNS an id6), and a re-keying changes
    SEVERAL rows at once. Eleven tests report that as eleven unrelated red lines; the grouping here is
    the diagnosis. It also makes the rules browsable as a set, which matters because the most
    dangerous mistake in this area is ADDING a rule that reports correct behavior.

    THE DETAIL IS ASSERTED, NOT ONLY THE RULE ID, on every row where two files are involved. These
    findings are unactionable without naming BOTH sides: "setid `topic` conflicts" tells a user
    nothing, while naming both descriptives tells them which to change. Two rows additionally assert
    what must NOT appear in the detail, which is how the cross-type carve-out is pinned.

    THE CLEAN ROWS ARE IN THE SAME TABLE and three of them are load-bearing policy rather than
    vacuity: a setid shared ACROSS types is CORRECT (D153 / spec `53kus-woy60` N1), a setid reused with a
    CONSISTENT descriptive is correct, and legacy HHMM names have no id6 slot to validate. Each is a
    check somebody might "helpfully" add back; the rows say why not.
    """

    #: (case, the files as (relative path, text), rules that must be reported EXACTLY (sorted, WITH
    #: DUPLICATES where a rule fires once per file), detail/location substrings required, substrings
    #: that must NOT appear anywhere in the findings, why this row exists)
    #:
    #: THE EXPECTED SET IS THE FULL SWEEP'S, so it includes rules the fixture trips for reasons
    #: unrelated to collisions: a synthetic spec has no `## Workflow history`, so every row carrying
    #: a spec also carries `attention.history-missing` (once per spec), and a `draft` plan with no
    #: remaining placeholders carries the `check.ipd-draft-ready-to-review` advisory. Those are real
    #: findings about these fixtures and listing them is deliberate: trimming the assertion to "the
    #: collision rules only" would let a content rule silently stop firing tree-wide.
    COLLISIONS = (
        (
            "the same id6 declared by a plan and a spec",
            (
                (f"{PLANS}/20260101-demo-01-dup111-a.ipd.md", _plan_text("dup111")),
                (
                    f"{SPECS}/20260101-demo-01-dup111-b.spec.md",
                    _spec_text("dup111", status="approved"),
                ),
            ),
            (ID6_COLLISION,),
            ("dup111", ".ipd.md"),
            (),
            "THE id6 IS THE IDENTITY, so two files claiming one is the fundamental violation: every "
            "`aw` verb resolves an artifact BY id6, so a duplicate means a command silently operates "
            "on whichever file it found first. The detail must name the OTHER file, or a user knows "
            "there is a clash without knowing with what",
        ),
        (
            "two plans sharing a setid with DIFFERENT descriptives",
            (
                (
                    f"{PLANS}/20260101-demo-01-aaa111-a.ipd.md",
                    _plan_text("aaa111", setid="demo", desc="Alpha"),
                ),
                (
                    f"{PLANS}/20260101-demo-02-bbb222-b.ipd.md",
                    _plan_text("bbb222", setid="demo", desc="Beta"),
                ),
            ),
            (SETID_COLLISION,),
            ("demo", "Alpha", "Beta", "descriptive"),
            (),
            "ONE SET, TWO NAMES is a genuine inconsistency in that Set's own name, and the finding "
            "must cite BOTH descriptives because that is the only information that says which to "
            "change",
        ),
        (
            "two SPECS conflicting under a setid a PLAN also uses",
            (
                (
                    f"{PLANS}/20260101-topic-01-aaa111-p.ipd.md",
                    _plan_text("aaa111", setid="topic", desc="PlanDesc"),
                ),
                (
                    f"{SPECS}/20260101-topic-01-bbb222-s1.spec.md",
                    _spec_text("bbb222", setid="topic", desc="Alpha"),
                ),
                (
                    f"{SPECS}/20260101-topic-02-ccc333-s2.spec.md",
                    _spec_text("ccc333", setid="topic", desc="Beta"),
                ),
            ),
            (SETID_COLLISION,),
            (".spec.md", "Alpha", "Beta"),
            ("PlanDesc", ".ipd.md"),
            "THE SHARED-SLOT CASE (spec `53kus-woy60` N5), and the row that pins WHY `seen_sets` is keyed "
            "per `(type, setid)` rather than by setid alone. `SUPPORTED` iterates `plans` FIRST, so "
            "with a setid-only key the plan occupied the slot the spec-vs-spec comparison needed and "
            "the genuine Alpha/Beta conflict was NEVER reported. Measured: the setid-keyed version "
            "emitted two cross-type findings and missed this one, while a same-type GUARD alone "
            "emitted nothing at all, turning a noisy miss into a silent one. The must-NOT column is "
            "what proves the finding is between the two SPECS. WHICH spec is first-seen is "
            "filesystem-iteration order and is deliberately not asserted",
        ),
        (
            "one setid used by a plan and a spec, no descriptives",
            (
                (
                    f"{PLANS}/20260101-topic-01-aaa111-p.ipd.md",
                    _plan_text("aaa111", setid="topic"),
                ),
                (
                    f"{SPECS}/20260101-topic-01-bbb222-s.spec.md",
                    _spec_text("bbb222", setid="topic"),
                ),
            ),
            (),
            (),
            ("setid",),
            "A SETID IS A SHARED CROSS-TYPE TOPIC LABEL (D153 / spec `53kus-woy60` N1), so one token under "
            "two record types is CORRECT and must report NOTHING about the setid. This row exists so "
            "the cross-type branch removed by E-01 cannot be re-added as a 'missing' check: it "
            "reported 29 findings on this repository's own default scope, EVERY ONE of them for "
            "endorsed behavior. No `info`-severity variant either (spec `53kus-woy60` OQ-01 rejected it, "
            "because narrating the normal state teaches a reader to ignore the output)",
        ),
        (
            "one setid used by a plan and a walkthrough (the 96nad-baw84 shape)",
            (
                (
                    f"{PLANS}/20260101-topic-01-aaa111-p.ipd.md",
                    _plan_text("aaa111", setid="topic", desc="shared topic"),
                ),
                (
                    f"{WALK}/20260101-topic-01-bbb222-w.walkthrough.md",
                    _walk_text("bbb222", setid="topic (shared topic)"),
                ),
            ),
            (),
            (),
            ("setid",),
            "THE 96nad-baw84 SHAPE: a plan in pending and a walkthrough sharing a setid across types. "
            "The existing cross-type clean row uses plans-plus-SPECS and therefore never covered "
            "walkthroughs, leaving room for the regression 96nad-baw84 reported. The walkthrough must "
            "declare its own `- Id:` so the row cannot pass by accidentally tripping "
            "`check.id6-identity-slot` instead. Expected rules is () because an approved plan and "
            "walkthrough trip no incidental rules in the full sweep",
        ),
        (
            "one setid reused with a CONSISTENT descriptive",
            (
                (
                    f"{PLANS}/20260101-topic-01-aaa111-a.ipd.md",
                    _plan_text("aaa111", setid="topic", desc="Alpha"),
                ),
                (
                    f"{PLANS}/20260101-topic-02-bbb222-b.ipd.md",
                    _plan_text("bbb222", setid="topic", desc="Alpha"),
                ),
            ),
            (),
            (),
            ("setid",),
            "THE NORMAL STATE OF EVERY MULTI-PLAN SET: members share the setid AND the descriptive. "
            "Paired with the Alpha/Beta row above, these two state the rule precisely (the "
            "DESCRIPTIVE must agree, not the setid be unique), which neither can state alone",
        ),
        (
            "two different id6 under two different setids",
            (
                (
                    f"{PLANS}/20260101-demo-01-aaa111-a.ipd.md",
                    _plan_text("aaa111", desc="Demo"),
                ),
                (
                    f"{SPECS}/20260101-other-01-bbb222-b.spec.md",
                    _spec_text("bbb222", setid="other"),
                ),
            ),
            (),
            (),
            ("collision",),
            "THE FULLY CLEAN TREE, and the anti-vacuity row for all three rules at once: a collision "
            "pass that reported on every pair of files would satisfy every flagging row above",
        ),
        (
            "a file whose declared Id differs from its filename slot",
            (
                (
                    f"{PLANS}/20260101-demo-01-slotaa-a.ipd.md",
                    _plan_text("fmbbb1", status="draft"),
                ),
            ),
            (IDENTITY_SLOT, DRAFT_READY),
            ("slotaa", "fmbbb1"),
            (),
            "IDENTITY-SLOT RULE (a), DECISIONS D140: the `<id6>` in the filename IS the file's "
            "identity, so it must EQUAL the declared `- Id:`. When they disagree, a name-based lookup "
            "and a content-based lookup resolve to different artifacts. The detail must cite BOTH "
            "ids, since either one could be the typo",
        ),
        (
            "a walkthrough with no declared Id whose slot is a PLAN's identity",
            (
                (
                    f"{PLANS}/20260101-demo-01-abc123-plan.ipd.md",
                    _plan_text("abc123", status="draft"),
                ),
                (
                    f"{WALK}/20260101-demo-01-abc123-execution.walkthrough.md",
                    _walk_text(),
                ),
            ),
            (IDENTITY_SLOT, DRAFT_READY),
            ("execution.walkthrough.md", "abc123", "plan.ipd.md"),
            (),
            "IDENTITY-SLOT RULE (b), the `65seb-xud22` case: a file declaring NO Id must not SQUAT on "
            "another file's id6 in its filename slot. This is the half that needs global knowledge "
            "(who OWNS `abc123`), which is why `check_collisions` gathers every file's declared and "
            "slot ids before evaluating. The finding must name the offender AND the owner",
        ),
        (
            "a file whose declared Id EQUALS its slot, beside another owning its own",
            (
                (
                    f"{PLANS}/20260101-demo-01-abc123-ok.ipd.md",
                    _plan_text("abc123", status="draft"),
                ),
                (
                    f"{WALK}/20260101-demo-01-def456-own.walkthrough.md",
                    _walk_text("def456"),
                ),
            ),
            (DRAFT_READY,),
            (),
            (IDENTITY_SLOT,),
            "THE CONFORMANT SHAPE of both slot rules at once, and the anti-vacuity row for them: a "
            "slot rule that flagged every file with an id6 in its name would satisfy both flagging "
            "rows above. The walkthrough declares its OWN id6, which is rule (b) satisfied rather "
            "than merely dodged",
        ),
        (
            "legacy HHMM names whose slug's first word looks like an id6",
            (
                (
                    f"{PLANS}/20260101-1357-01-assess-bugs.ipd.md",
                    # A CONFORMANT BODY under a legacy FILENAME, which is precisely this row's subject:
                    # the defect (or non-defect) under test is the NAME, so the body must not contribute
                    # findings of its own. `check.ipd-lint-diagnostic` (lintreach `54vor-paz95`) runs the real
                    # linter over the plans sweep, and the inline stub this row used to carry tripped 20
                    # `IPD-*` diagnostics, which would have made the row fail for a reason unrelated to
                    # the slot-parsing trap it exists to guard. `_plan_text` supplies the `- Id:` this
                    # row needs (a declared id6 ABSENT from its own filename, which is what
                    # `check.identity-absent-from-name` reports here on purpose). `draft` is retained
                    # because this row's expected set includes `check.ipd-draft-ready-to-review`, which
                    # only fires on a placeholder-free `draft`.
                    _plan_text("97huf-for50", status="draft"),
                ),
                (
                    f"{WALK}/20260101-1033-01-assess-bugs-and-tests.walkthrough.md",
                    _walk_text(),
                ),
            ),
            # IDENTITY_ABSENT FIRES TWICE ON THE ONE PLAN, AND BOTH ARE CORRECT. That rule reports each
            # declared identity absent from a pre-id6-grammar filename, and a conformant body declares
            # `- Set:` as well as `- Id:`, so this legacy `YYYYMMDD-HHMM-NN-<slug>` name is missing both.
            # It counted once only because the old stub body omitted `- Set:` entirely, i.e. the single
            # count was an artifact of an incomplete fixture rather than a property of the rule.
            # Duplicates in an expected set are the established convention in this table ("WITH
            # DUPLICATES where a rule fires once per file"), and the MUST-NOT column below still holds
            # the line this row exists for: `check.id6-identity-slot` must NOT appear.
            (DRAFT_READY, IDENTITY_ABSENT, IDENTITY_ABSENT),
            (),
            (IDENTITY_SLOT,),
            "THE MASS-FLAGGING TRAP: in `YYYYMMDD-HHMM-NN-<slug>` the 4-digit HHMM occupies the "
            "setid segment and the slug's first word (`assess`) is six lowercase characters, so a "
            "naive slot parser reads `assess` as an id6 and flags every legacy file in the tree. "
            "Only a filename whose slot parses as a REAL id6 via the naming authority is checked, and "
            "this row is what holds that line. THE MUST-NOT COLUMN IS THE LOAD-BEARING HALF: findtier "
            "`35gic-teh45` added `check.identity-absent-from-name`, which reports this record ON PURPOSE "
            "(its declared `Id: 97huf-for50` is absent from its own filename, so `aw find` cannot locate "
            "it by name), and the two rules must stay DISTINGUISHABLE - `check.id6-identity-slot` is "
            "an `error` about a foreign id6 in a real slot, while the advisory is a `warning` about a "
            "grandfathered name. This row passing with BOTH ids would mean the trap re-opened",
        ),
        # PATH LITERALS, NOT CONSTANTS: written as literals rather than through the
        # PLANS/WALK constants (which point at pending/ and the live walkthroughs dir)
        # because the fixtures are terminal on purpose. Tidying them onto constants
        # would silently retire both rows.
        (
            "a walkthrough with no declared Id whose slot is a RETIRED plan's identity",
            (
                (
                    ".aw/records/plans/executed/20260101-demo-01-aaa111-a.ipd.md",
                    _plan_text("aaa111", status="executed"),
                ),
                (
                    ".aw/records/walkthroughs/20260101-demo-01-aaa111-w.walkthrough.md",
                    _walk_text(),
                ),
            ),
            (IDENTITY_SLOT,),
            (
                "20260101-demo-01-aaa111-w.walkthrough.md",
                "aaa111",
                "20260101-demo-01-aaa111-a.ipd.md",
            ),
            (),
            "IDENTITY-SLOT RULE (b) WITH A RETIRED OWNER (backlog 27jaf-mik88, collpop 79zef-men57): the "
            "fixture is TERMINAL ON PURPOSE and this row exists because the corpus, not the rule logic, "
            "is what regressed. An executed plan's id6 is permanently cited, so a live walkthrough "
            "squatting it in its identity slot must be reported even when the owner is in terminal "
            "history. The finding must name the offender AND the owner",
        ),
        (
            "a RETIRED plan whose declared Id differs from its filename slot",
            (
                (
                    ".aw/records/plans/executed/20260101-demo-01-slotaa-a.ipd.md",
                    _plan_text("fmbbb1", status="executed"),
                ),
            ),
            (IDENTITY_SLOT,),
            ("slotaa", "fmbbb1"),
            (),
            "IDENTITY-SLOT RULE (a) WITH A RETIRED VIOLATOR (backlog 27jaf-mik88, collpop 79zef-men57): the "
            "fixture is TERMINAL ON PURPOSE and this row exists because the corpus, not the rule logic, "
            "is what regressed. Rule (a) never consults another file, so widening only the global "
            "ownership gather would leave a retired violator blind while rule (b) passed. The detail "
            "must cite both ids",
        ),
    )

    def test_one_pass_reports_exactly_the_collisions_present(self):
        wrong = []
        clean_row_broken = False
        for case, files, expected, needles, forbidden, why in self.COLLISIONS:
            with _tree(files) as root:
                drift = ce.check_collisions(root)
                # The collision pass is also reached via the full sweep; that seam is asserted in
                # `EntryPointTests`, so here the subject is the pass itself plus whatever content rules
                # the same tree legitimately trips.
                all_drift = ce.check_types(root, ["all"])
            problems = []
            collision_rules = {ID6_COLLISION, SETID_COLLISION, IDENTITY_SLOT}
            got = _rules([d for d in drift if d.rule in collision_rules])
            want = sorted(r for r in expected if r in collision_rules)
            if got != want:
                if not want:
                    clean_row_broken = True
                problems.append(
                    f"`check_collisions` expected {want!r}, got {_counts(drift)}"
                )
            if _rules(all_drift) != sorted(expected):
                problems.append(
                    f"the full sweep over the same tree expected {sorted(expected)!r}, got "
                    f"{_counts(all_drift)}"
                )
            haystack = " | ".join(f"{d.location} {d.detail}" for d in drift)
            missing = [n for n in needles if n not in haystack]
            if missing:
                problems.append(
                    f"the findings never mention {missing!r}, so a user cannot tell WHICH files are "
                    f"involved; they said {haystack!r}"
                )
            leaked = [n for n in forbidden if n in haystack]
            if leaked:
                problems.append(
                    f"the findings must NOT mention {leaked!r}; they said {haystack!r}"
                )
            if problems:
                wrong.append(
                    f"  {case}:\n"
                    + "".join(f"    - {p}\n" for p in problems)
                    + f"    this row exists because: {why}"
                )
        note = ""
        if clean_row_broken:
            note = (
                " NOTE: a CLEAN row is among the failures, so the pass is now reporting endorsed "
                "behavior as a violation. If it is the cross-type setid row, the branch removed by "
                "E-01 is back: it emitted 29 findings on this repository's own default scope, every "
                "one of them correct behavior. If it is a legacy-name row, every pre-cutover file in "
                "the tree is being mass-flagged."
            )
        self.assertEqual(
            wrong,
            [],
            f"`check_collisions` was wrong for {len(wrong)} of {len(self.COLLISIONS)} trees.{note} "
            "All three rules come from ONE pass whose two data structures are the usual culprits "
            "(`seen_sets` keyed per `(type, setid)`, and the global record of who OWNS each id6), so "
            "read the grouping: the SHARED-SLOT row failing with the cross-type row means `seen_sets` "
            "was re-keyed by setid alone; both IDENTITY-SLOT rows failing means the global ownership "
            "gather was narrowed to one type; a DETAIL-only failure means the rule still fires but "
            "has stopped naming the other file, which makes it unactionable. FIX: these rule ids are "
            "consumed by users and CI, so a rule splitting or renumbering must be an intentional "
            f"update here.\n" + "\n".join(wrong),
        )

    @pytest.mark.core
    def test_the_setid_and_id6_rules_trace_to_their_own_invariants(self):
        """Kept separate: the claim is about the RULE REGISTRY, with no repository and no fixture.

        E-03: the setid rule's catalog home is I-16 (setid SEMANTICS), not I-09 (filename-grammar
        conformance), while the two id6 rules deliberately STAY on I-09 because the identity-slot rule
        genuinely concerns the filename slot. Spec `32fex-teh78` Section 4 records the correction.
        """
        self.assertEqual(ce.rule_spec(SETID_COLLISION).invariant, "I-16")
        self.assertEqual(ce.rule_spec(ID6_COLLISION).invariant, "I-09")
        self.assertEqual(ce.rule_spec(IDENTITY_SLOT).invariant, "I-09")

    @pytest.mark.core
    def test_the_setid_length_rules_are_registered_under_their_own_invariant(self):
        """setidlen 90noc-joc23 E-03/V-03. The two length rules are I-17, NOT I-16 and NOT I-09.

        I-16 is setid SEMANTICS (a shared topic label, not an identity) and a 30-character setid
        violates nothing that sentence says; I-09 is filename-grammar conformance, and the setid group
        in both naming regexes is deliberately UNBOUNDED so length can be a POLICY with two tiers and a
        cutover. Spec `32fex-teh78` Section 4 records the choice and why widening I-16 was refused.
        """
        warn = ce.rule_spec(SETID_LEN_WARN)
        err = ce.rule_spec(SETID_LEN_ERROR)
        self.assertEqual(warn.invariant, "I-17")
        self.assertEqual(err.invariant, "I-17")
        self.assertEqual(warn.severity, "warning")
        self.assertEqual(err.severity, "error")
        self.assertEqual(warn.determinism, ce.DET_DETERMINISTIC)
        self.assertEqual(err.determinism, ce.DET_DETERMINISTIC)
        # The length rules must NOT have been homed on the semantics invariant.
        self.assertNotEqual(warn.invariant, ce.rule_spec(SETID_COLLISION).invariant)

    def _identity_slot_normalization_tree(self) -> Path:
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        return _populate_tree(
            root,
            (
                (
                    f"{PLANS}/20260101-demo-01-abc123-owner.ipd.md",
                    _plan_text("abc123"),
                ),
                (
                    f"{PLANS}/20260101-demo-02-abc123-mismatch.ipd.md",
                    _plan_text("def456"),
                ),
                (
                    f"{WALK}/20260101-demo-01-abc123-w1.walkthrough.md",
                    _walk_text(),
                ),
                (
                    f"{WALK}/20260101-demo-01-xyz789-w2.walkthrough.md",
                    _walk_text(),
                ),
                (
                    f"{WALK}/20260101-demo-02-xyz789-w3.walkthrough.md",
                    _walk_text(),
                ),
            ),
        )

    @pytest.mark.core
    def test_identity_slot_details_normalize_paths_across_all_three_branches(self):
        """Kept separate: pins repo-relative POSIX normalization across all three `_check_identity_slots` branches (IPD 40jox-wok93)."""
        root = self._identity_slot_normalization_tree()
        root_markers = {str(root), str(root.resolve())}
        drift = [d for d in ce.check_collisions(root) if d.rule == IDENTITY_SLOT]
        by_name = {Path(d.location).name: d for d in drift}
        self.assertEqual(
            set(by_name),
            {
                "20260101-demo-02-abc123-mismatch.ipd.md",
                "20260101-demo-01-abc123-w1.walkthrough.md",
                "20260101-demo-01-xyz789-w2.walkthrough.md",
                "20260101-demo-02-xyz789-w3.walkthrough.md",
            },
        )
        expected_substrings = {
            "20260101-demo-02-abc123-mismatch.ipd.md": (
                f"; id6 abc123 is owned by {PLANS}/20260101-demo-01-abc123-owner.ipd.md"
            ),
            "20260101-demo-01-abc123-w1.walkthrough.md": (
                f"(declared by {PLANS}/20260101-demo-01-abc123-owner.ipd.md)"
            ),
            "20260101-demo-01-xyz789-w2.walkthrough.md": (
                f"in the identity slot of {WALK}/20260101-demo-02-xyz789-w3.walkthrough.md"
            ),
            "20260101-demo-02-xyz789-w3.walkthrough.md": (
                f"in the identity slot of {WALK}/20260101-demo-01-xyz789-w2.walkthrough.md"
            ),
        }
        for name, expected in expected_substrings.items():
            finding = by_name[name]
            self.assertIn(expected, finding.detail)
            for marker in root_markers:
                self.assertNotIn(marker, finding.detail)

    @pytest.mark.core
    def test_check_identity_slots_direct_without_repo_root_normalizes_paths(self):
        """Kept separate: exercises direct 1-argument `_check_identity_slots(records)` fallback with `repo_root=None` (IPD 40jox-wok93)."""
        tmp_root = Path(tempfile.gettempdir()).resolve()
        fake_repo = tmp_root / "fake-repo"
        external = tmp_root / "external"
        records = [
            (
                str(
                    fake_repo
                    / ".aw/records/plans/pending/20260101-demo-01-abc123-owner.ipd.md"
                ),
                "abc123",
                "abc123",
            ),
            (
                str(
                    fake_repo
                    / ".aw/records/plans/pending/20260101-demo-02-abc123-mismatch.ipd.md"
                ),
                "def456",
                "abc123",
            ),
            (
                str(
                    fake_repo
                    / ".aw/records/walkthroughs/20260101-demo-01-abc123-w1.walkthrough.md"
                ),
                None,
                "abc123",
            ),
            (
                str(
                    fake_repo
                    / ".aw/records/walkthroughs/20260101-demo-01-xyz789-w2.walkthrough.md"
                ),
                None,
                "xyz789",
            ),
            (
                str(
                    fake_repo
                    / ".aw/records/walkthroughs/20260101-demo-02-xyz789-w3.walkthrough.md"
                ),
                None,
                "xyz789",
            ),
            (
                str(external / "20260101-demo-01-ext111-owner.ipd.md"),
                "ext111",
                "ext111",
            ),
            (
                str(external / "20260101-demo-02-ext111-mismatch.ipd.md"),
                "ext222",
                "ext111",
            ),
            (
                str(external / "20260101-demo-01-ext111-w1.walkthrough.md"),
                None,
                "ext111",
            ),
            (
                str(external / "20260101-demo-01-ext333-w2.walkthrough.md"),
                None,
                "ext333",
            ),
            (
                str(external / "20260101-demo-02-ext333-w3.walkthrough.md"),
                None,
                "ext333",
            ),
        ]
        drift = ce._check_identity_slots(records)
        by_name = {Path(d.location).name: d for d in drift}
        expected_substrings = {
            "20260101-demo-02-abc123-mismatch.ipd.md": (
                "; id6 abc123 is owned by .aw/records/plans/pending/20260101-demo-01-abc123-owner.ipd.md"
            ),
            "20260101-demo-01-abc123-w1.walkthrough.md": (
                "(declared by .aw/records/plans/pending/20260101-demo-01-abc123-owner.ipd.md)"
            ),
            "20260101-demo-01-xyz789-w2.walkthrough.md": (
                "in the identity slot of .aw/records/walkthroughs/20260101-demo-02-xyz789-w3.walkthrough.md"
            ),
            "20260101-demo-02-xyz789-w3.walkthrough.md": (
                "in the identity slot of .aw/records/walkthroughs/20260101-demo-01-xyz789-w2.walkthrough.md"
            ),
            "20260101-demo-02-ext111-mismatch.ipd.md": (
                "; id6 ext111 is owned by 20260101-demo-01-ext111-owner.ipd.md"
            ),
            "20260101-demo-01-ext111-w1.walkthrough.md": (
                "(declared by 20260101-demo-01-ext111-owner.ipd.md)"
            ),
            "20260101-demo-01-ext333-w2.walkthrough.md": (
                "in the identity slot of 20260101-demo-02-ext333-w3.walkthrough.md"
            ),
            "20260101-demo-02-ext333-w3.walkthrough.md": (
                "in the identity slot of 20260101-demo-01-ext333-w2.walkthrough.md"
            ),
        }
        self.assertEqual(set(by_name), set(expected_substrings))
        for name, expected in expected_substrings.items():
            detail = by_name[name].detail
            self.assertIn(expected, detail)
            self.assertNotIn(str(fake_repo), detail)
            self.assertNotIn(fake_repo.as_posix(), detail)
            self.assertNotIn(str(external), detail)
            self.assertNotIn(external.as_posix(), detail)

    def test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths(self):
        """Kept separate: drives `aw check all --json` and `--agent --verbose` (in-process via `run_cli_inproc`) to verify normalized `detail` on both CLI surfaces (IPD 40jox-wok93)."""
        root = self._identity_slot_normalization_tree()
        root_markers = {str(root), str(root.resolve())}
        repo_root = Path(__file__).resolve().parents[1]
        cli_env = {"AW_NO_REEXEC": "1"}

        expected_substrings = {
            f"{PLANS}/20260101-demo-02-abc123-mismatch.ipd.md": (
                f"; id6 abc123 is owned by {PLANS}/20260101-demo-01-abc123-owner.ipd.md"
            ),
            f"{WALK}/20260101-demo-01-abc123-w1.walkthrough.md": (
                f"(declared by {PLANS}/20260101-demo-01-abc123-owner.ipd.md)"
            ),
            f"{WALK}/20260101-demo-01-xyz789-w2.walkthrough.md": (
                f"in the identity slot of {WALK}/20260101-demo-02-xyz789-w3.walkthrough.md"
            ),
            f"{WALK}/20260101-demo-02-xyz789-w3.walkthrough.md": (
                f"in the identity slot of {WALK}/20260101-demo-01-xyz789-w2.walkthrough.md"
            ),
        }

        def _assert_findings(surface: str, entries: list[dict]) -> None:
            slot_entries = [e for e in entries if e.get("rule") == IDENTITY_SLOT]
            by_loc = {
                str(e.get("location") or "").replace("\\", "/"): e for e in slot_entries
            }
            self.assertEqual(
                set(by_loc),
                set(expected_substrings),
                f"{surface}: unexpected check.id6-identity-slot locations: {slot_entries!r}",
            )
            for loc, expected in expected_substrings.items():
                detail = by_loc[loc].get("detail", "")
                self.assertIn(expected, detail, f"{surface} ({loc}): {detail!r}")
                for marker in root_markers:
                    self.assertNotIn(marker, detail, f"{surface} ({loc}): {detail!r}")

        # 1. --json surface: diagnostics and data.policy_findings
        json_proc = run_cli_inproc(
            ["check", "all", "--json", "--dir", str(root)],
            cwd=repo_root,
            env_overrides=cli_env,
        )
        self.assertEqual(
            json_proc.returncode,
            1,
            f"--json exit={json_proc.returncode} stdout={json_proc.stdout!r} stderr={json_proc.stderr!r}",
        )
        json_payload = json.loads(json_proc.stdout)
        _assert_findings("--json diagnostics", json_payload.get("diagnostics", []))
        _assert_findings(
            "--json data.policy_findings",
            json_payload.get("data", {}).get("policy_findings", []),
        )

        # 2. --agent --verbose surface: diagnostics
        agent_proc = run_cli_inproc(
            ["check", "all", "--agent", "--verbose", "--dir", str(root)],
            cwd=repo_root,
            env_overrides=cli_env,
        )
        self.assertEqual(
            agent_proc.returncode,
            1,
            f"--agent --verbose exit={agent_proc.returncode} stdout={agent_proc.stdout!r} stderr={agent_proc.stderr!r}",
        )
        agent_records = [
            json.loads(line)
            for line in agent_proc.stdout.splitlines()
            if line.strip().startswith("{")
        ]
        agent_diags: list[dict] = []
        for rec in agent_records:
            agent_diags.extend(rec.get("diagnostics", []))
        _assert_findings("--agent --verbose diagnostics", agent_diags)


class LifecyclePlacementTests(unittest.TestCase):
    """Tests for artifact lifecycle placement checking (IPD 28kuz-vuy67, backlog 67xev-kus36).

    Asserts that artifact identities occupying more than one lifecycle location are reported
    deterministically across all lifecycle-bearing record types (plans, specs, backlog, prompts).
    """

    _LEGACY_BODY = (
        "# IPD: check_engine fixture\n\n"
        "- Date: 2026-01-01\n"
        "- Kind: child\n"
        "- Concern: a check_engine fixture\n"
        "- Scope: a check_engine fixture\n"
        "- Scope-Paths: x.py\n"
        "- Item-Dependencies: none\n"
        "- Status: approved\n"
        "- Readiness: go-pending-approval\n"
        "- Work-Kind: chore\n"
        "- Priority: medium\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Highest E allocated: 01\n"
        "- Author: fixture\n"
        "- Approval: 2026-01-01, recorded via aw ipd set\n\n"
        "## Workflow history\n\n"
        "- 2026-01-01 approved (t): created.\n"
        "- 2026-01-01 /plan-review (t): APPROVE\n\n"
        "## Goal\n\nx\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 do it.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n- none\n\n"
        "## Findings\n\n"
        "| Id | Severity | Area | What | Evidence |\n|---|---|---|---|---|\n"
        "| F-1 | LOW | x | y | z |\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. do it\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "- nothing deferred.\n  - Carrier-Declined: a fixture has no obligations.\n\n"
        "## Scope check\n\n- Over-scope: none\n- Under-scope: none\n\n"
        "## Required tests / validation\n\nthe suite\n\n"
        "## Spec / documentation sync\n\nnone\n\n"
        "## Open questions\n\nnone\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: paste it\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n- Cohesion rationale: not required\n"
    )

    @staticmethod
    def _bklg_writer(status: str, summary: str):
        def _write(root: Path, rel: str) -> Path:
            meta_p = root / ".aw" / "records" / "meta" / "ccc333.jsonl"
            if meta_p.exists():
                from agent_workflows import artifact_meta as _meta

                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(
                    _meta.render_in_file_mirror("ccc333", "backlog", status)
                    + f"\n# Backlog: {summary}\n\n## Detail\n\nx\n",
                    encoding="utf-8",
                )
                return p
            return RecordBuilder(root).materialize(
                "backlog",
                id6="ccc333",
                fields={
                    "status": status,
                    "set": "demo",
                    "priority": "high",
                    "work_kind": "feature",
                    "summary": summary,
                    "created_day": "2026-01-01",
                },
                body=f"# Backlog: {summary}\n\n## Detail\n\nx\n",
                destination=rel,
            )

        return _write

    _BKLG_OPEN = _bklg_writer.__func__("open", "Open")
    _BKLG_DONE = _bklg_writer.__func__("done", "Done")

    @staticmethod
    def _RESEARCH_TEXT(root: Path, rel: str) -> Path:
        return RecordBuilder(root).materialize(
            "research",
            id6="ddd444",
            fields={
                "set": "demo",
                "created_day": "2026-01-01",
                "topic": "test doc",
                "status": "reference",
            },
            body="# Research: test doc\n\n## Summary\n\nx\n",
            destination=rel,
        )

    #: (case, the files as (relative path, text), rules expected from full sweep, why this row exists)
    ROWS = (
        (
            "row (a) modern names with same declared Id in pending/ and executed/",
            (
                (
                    f"{PLANS}/20260101-demo-01-aaa111-ok.ipd.md",
                    _plan_text("aaa111", status="approved"),
                ),
                (
                    ".aw/records/plans/executed/20260101-demo-01-aaa111-ok.ipd.md",
                    _plan_text("aaa111", status="executed"),
                ),
            ),
            (ID6_COLLISION, LIFECYCLE_PLACEMENT),
            "THE MODERN CASE: both copies declare the same Id, so check.id6-collision fires and the new "
            "lifecycle placement rule also fires. Neither suppresses the other.",
        ),
        (
            "row (b) legacy names with no declared Id in pending/ and executed/",
            (
                (f"{PLANS}/20260101-1357-01-assess-bugs.ipd.md", _LEGACY_BODY),
                (
                    ".aw/records/plans/executed/20260101-1357-01-assess-bugs.ipd.md",
                    _LEGACY_BODY,
                ),
            ),
            (IDENTITY_ABSENT, IPD_LINT_DIAGNOSTIC, LIFECYCLE_PLACEMENT),
            "THE LEGACY ROW AND LOAD-BEARING PROOF OF THE STEM KEY: neither copy declares an Id, so "
            "check.id6-collision is SILENT. Only the stem key sees the duplication.",
        ),
        (
            "row (c) sharded path executed/202609/ alongside pending/",
            (
                (
                    f"{PLANS}/20260101-demo-01-aaa111-ok.ipd.md",
                    _plan_text("aaa111", status="approved"),
                ),
                (
                    ".aw/records/plans/executed/202609/20260101-demo-01-aaa111-ok.ipd.md",
                    _plan_text("aaa111", status="executed"),
                ),
            ),
            (ID6_COLLISION, LIFECYCLE_PLACEMENT),
            "SHARD SAFETY: bucket resolves to 'executed' and not '202609', so exactly one finding fires.",
        ),
        (
            "row (d) clean row, two genuinely different artifacts",
            (
                (
                    f"{PLANS}/20260101-demo-01-aaa111-ok.ipd.md",
                    _plan_text("aaa111", status="approved"),
                ),
                (
                    ".aw/records/plans/executed/20260101-demo-02-bbb222-ok.ipd.md",
                    _plan_text("bbb222", status="executed"),
                ),
            ),
            (),
            "CLEAN BASELINE: two different artifacts in different directories fire nothing.",
        ),
        (
            "row (e) non-plan backlog row in open/ and done/",
            (
                (
                    ".aw/records/backlog/open/20260101-demo-01-ccc333-item.backlog.md",
                    _BKLG_OPEN,
                ),
                (
                    ".aw/records/backlog/done/20260101-demo-01-ccc333-item.backlog.md",
                    _BKLG_DONE,
                ),
            ),
            (ID6_COLLISION, LIFECYCLE_PLACEMENT),
            "NON-PLAN COVERAGE: proves the predicate is not plan-only and operates over backlog vocabulary.",
        ),
        (
            "row (f) flat-tree research row placing two same-stem files in same directory",
            (
                (
                    ".aw/records/research/20260101-demo-01-ddd444-topic.research-report.md",
                    _RESEARCH_TEXT.__func__,
                ),
            ),
            (),
            "FLAT TREE EXCLUSION: flat trees have no lifecycle subdirectories; placement rule is absent.",
        ),
    )

    def test_six_row_regression_table(self):
        """E-04: Validate all six rows of the lifecycle placement regression table."""
        wrong = []
        for case, files, expected, why in self.ROWS:
            with _tree(files) as root:
                all_drift = ce.check_types(root, ["all"])
            got = _rules(all_drift)
            want = sorted(expected)
            if got != want:
                wrong.append(
                    f"{case}:\n  expected {want!r}\n  got {got!r}\n  why: {why}"
                )
        self.assertEqual(wrong, [], "\n".join(wrong))

    def test_default_scope_retired_filter_does_not_hide_terminal_copy(self):
        """E-04: Under default scope (include_retired=False), the placement rule still fires."""
        files = self.ROWS[0][1]
        with _tree(files) as root:
            drift = ce.check_types(root, ["all"], include_retired=False)
        self.assertIn(LIFECYCLE_PLACEMENT, _rules(drift))

    def test_legacy_row_falsification_fails_without_stem_key(self):
        """E-04 / V-04: Falsification - legacy row fails against declared-Id-only grouping."""
        from unittest import mock

        with _tree(self.ROWS[1][1]) as root:
            # With stem key (normal operation):
            normal_drift = ce.check_types(root, ["all"])
            self.assertIn(LIFECYCLE_PLACEMENT, _rules(normal_drift))

            # Temporarily mock stem grouping to simulate declared-Id-only implementation:
            orig_find = ce.find_lifecycle_placement_conflicts

            def declared_id_only(records):
                conflicts = orig_find(records)
                # Filter out stem-keyed findings
                return {k: v for k, v in conflicts.items() if k.kind != "stem"}

            with mock.patch.object(
                ce, "find_lifecycle_placement_conflicts", side_effect=declared_id_only
            ):
                falsified_drift = ce.check_types(root, ["all"])
                self.assertNotIn(LIFECYCLE_PLACEMENT, _rules(falsified_drift))

    @pytest.mark.core
    def test_pure_core_filesystem_independence(self):
        """E-01 / V-01: Core runs on synthetic paths without touching disk."""
        records = [
            (
                "plans/pending/20260101-demo-01-syn001-a.ipd.md",
                RecordBuilder().plan(id6="syn001", status="approved", text_only=True),
            ),
            (
                "plans/executed/20260101-demo-01-syn001-a.ipd.md",
                RecordBuilder().plan(id6="syn001", status="executed", text_only=True),
            ),
        ]
        conflicts = ce.find_lifecycle_placement_conflicts(records)
        self.assertEqual(len(conflicts), 1)
        ident = list(conflicts.keys())[0]
        self.assertEqual(ident.kind, "declared-id")
        self.assertEqual(ident.value, "syn001")
        locs = conflicts[ident]
        self.assertEqual(len(locs), 2)
        self.assertEqual([loc.bucket for loc in locs], ["executed", "pending"])

    @pytest.mark.core
    def test_pure_core_text_none_stem_only(self):
        """E-01 / V-01: Supplying no text produces stem-keyed answers only (no declared-Id key)."""
        records = [
            "plans/pending/20260101-demo-01-syn002-b.ipd.md",
            "plans/executed/20260101-demo-01-syn002-b.ipd.md",
        ]
        conflicts = ce.find_lifecycle_placement_conflicts(records)
        self.assertEqual(len(conflicts), 1)
        ident = list(conflicts.keys())[0]
        self.assertEqual(ident.kind, "stem")
        self.assertEqual(ident.value, "20260101-demo-01-syn002-b.ipd.md")
        self.assertNotIn("declared-id", [k.kind for k in conflicts.keys()])

    @pytest.mark.core
    def test_type_domain_and_flat_tree_skip(self):
        """E-01 / V-01: Domain covers exactly the 4 LIFECYCLE_SUBDIRS types; flat types are skipped."""
        from agent_workflows import lifecycle_dirs as _LD

        self.assertEqual(
            sorted(_LD.LIFECYCLE_SUBDIRS.keys()),
            ["backlog", "plans", "prompts", "specs"],
        )
        flat_records = [
            ("research/20260101-demo-01-res001-topic.research-report.md", None),
            ("research/20260101-demo-01-res001-topic.research-report.md", None),
        ]
        self.assertEqual(ce.find_lifecycle_placement_conflicts(flat_records), {})

    @pytest.mark.core
    def test_specs_and_backlog_bucket_vocabularies(self):
        """E-01 / V-01: Bucket vocabularies come from LIFECYCLE_SUBDIRS[type], not plan literals."""
        from agent_workflows import lifecycle_dirs as _LD

        specs_records = [
            (
                "specs/draft/20260101-spc111-01-spc111-test.spec.md",
                RecordBuilder().spec(id6="spc111", status="draft", text_only=True),
            ),
            (
                "specs/approved/20260101-spc111-01-spc111-test.spec.md",
                RecordBuilder().spec(id6="spc111", status="approved", text_only=True),
            ),
        ]
        conflicts_s = ce.find_lifecycle_placement_conflicts(specs_records)
        buckets_s = sorted(loc.bucket for loc in list(conflicts_s.values())[0])
        self.assertEqual(buckets_s, ["approved", "draft"])
        for b in buckets_s:
            self.assertIn(b, _LD.LIFECYCLE_SUBDIRS["specs"])

        bklg_records = [
            (
                "backlog/open/20260101-bkl111-01-bkl111-test.backlog.md",
                RecordBuilder().backlog(id6="bkl111", status="open", text_only=True),
            ),
            (
                "backlog/done/20260101-bkl111-01-bkl111-test.backlog.md",
                RecordBuilder().backlog(id6="bkl111", status="done", text_only=True),
            ),
        ]
        conflicts_b = ce.find_lifecycle_placement_conflicts(bklg_records)
        buckets_b = sorted(loc.bucket for loc in list(conflicts_b.values())[0])
        self.assertEqual(buckets_b, ["done", "open"])
        for b in buckets_b:
            self.assertIn(b, _LD.LIFECYCLE_SUBDIRS["backlog"])

    def test_finding_messages_and_terminal_semantics(self):
        """E-03 / V-03: Finding text names both paths, buckets, statuses; terminal semantics handled."""
        from agent_workflows import run_selection_policy as _rsp

        # 1. Plans pair: pending/ + executed/
        with _tree(self.ROWS[0][1]) as root_plans:
            drift_plans = [
                d
                for d in ce.check_lifecycle_placement(root_plans)
                if d.rule == LIFECYCLE_PLACEMENT
            ]
        self.assertEqual(len(drift_plans), 1)
        d_p = drift_plans[0]
        self.assertIn("pending", d_p.detail)
        self.assertIn("executed", d_p.detail)
        self.assertIn("approved", d_p.detail)
        self.assertIn("executed", d_p.detail)
        self.assertIn("terminal directory 'executed'", d_p.detail)
        self.assertIn("is stale", d_p.detail)
        self.assertIn("remove stale copy", d_p.recovery)
        # Sibling defect 73mug-nav31: ensure message does not merely repeat bare basename without directory
        basename = "20260101-demo-01-aaa111-ok.ipd.md"
        self.assertNotIn(f"{basename} also in {basename}", d_p.detail)
        self.assertNotIn(f"{basename} also on {basename}", d_p.detail)
        self.assertIn("/pending/", d_p.detail)
        self.assertIn("/executed/", d_p.detail)

        # 2. Backlog pair: open/ + done/ (is_in_terminal_directory answers False for both)
        with _tree(self.ROWS[4][1]) as root_bklg:
            p_open = str(
                root_bklg
                / ".aw/records/backlog/open/20260101-demo-01-ccc333-item.backlog.md"
            )
            p_done = str(
                root_bklg
                / ".aw/records/backlog/done/20260101-demo-01-ccc333-item.backlog.md"
            )
            self.assertFalse(_rsp.is_in_terminal_directory(p_open))
            self.assertFalse(_rsp.is_in_terminal_directory(p_done))
            drift_bklg = [
                d
                for d in ce.check_lifecycle_placement(root_bklg)
                if d.rule == LIFECYCLE_PLACEMENT
            ]
        self.assertEqual(len(drift_bklg), 1)
        d_b = drift_bklg[0]
        self.assertNotIn("terminal directory", d_b.detail)
        self.assertNotIn("is stale", d_b.detail)
        self.assertIn("open", d_b.detail)
        self.assertIn("done", d_b.detail)

        # 3. Reusable plans pair: pending/ + reusable/ (is_in_terminal_directory answers True for reusable)
        with _tree(
            [
                (
                    f"{PLANS}/20260101-demo-01-aaa111-ok.ipd.md",
                    _plan_text("aaa111", status="approved"),
                ),
                (
                    ".aw/records/plans/reusable/20260101-demo-01-aaa111-ok.ipd.md",
                    _plan_text("aaa111", status="approved"),
                ),
            ]
        ) as root_reuse:
            p_reuse = str(
                root_reuse
                / ".aw/records/plans/reusable/20260101-demo-01-aaa111-ok.ipd.md"
            )
            self.assertTrue(_rsp.is_in_terminal_directory(p_reuse))
            drift_reuse = [
                d
                for d in ce.check_lifecycle_placement(root_reuse)
                if d.rule == LIFECYCLE_PLACEMENT
            ]
        self.assertEqual(len(drift_reuse), 1)
        d_r = drift_reuse[0]
        self.assertNotIn("supersedes", d_r.detail)
        self.assertNotIn("terminal directory", d_r.detail)
        self.assertIn("pending", d_r.detail)
        self.assertIn("reusable", d_r.detail)

    @pytest.mark.core
    def test_rule_registry_entry(self):
        """E-02: Rule registry entry asserts error severity and empty invariant."""
        spec = ce.rule_spec(LIFECYCLE_PLACEMENT)
        self.assertEqual(spec.severity, "error")
        self.assertEqual(spec.assurance, ce.ASSURANCE_REPOSITORY)
        self.assertEqual(spec.determinism, ce.DET_DETERMINISTIC)
        self.assertEqual(spec.invariant, "")

    def test_raising_predicate_does_not_suppress_sibling_cross_tree_rules(self):
        """E-02 / V-02: Raising check_lifecycle_placement does not suppress check_collisions."""
        from unittest import mock

        with _tree(self.ROWS[0][1]) as root:
            with mock.patch.object(
                ce,
                "check_lifecycle_placement",
                side_effect=RuntimeError("simulated error"),
            ):
                drift = ce.check_types(root, ["all"])
                self.assertIn(ID6_COLLISION, _rules(drift))


class Id6OutsideMetadataRegionTests(unittest.TestCase):
    """`check.id6-outside-metadata-region` reports an `- Id:` below the metadata region, EXCEPT inside a
    fenced code block, where it is a quotation by construction (the author fenced it as an example).

    Both rows are needed: the fenced row alone would pass for a rule that never fires, and the
    unfenced row alone would pass for the pre-fix rule that flagged quoted examples too.
    """

    NAME = ".aw/records/walkthroughs/20260101-probe-01-prb001-probe.walkthrough.md"

    def _drift(self, text):
        with _tree([(self.NAME, text)]) as root:
            return ce.check_id_outside_metadata_region(root)

    def test_a_quoted_id_inside_a_fence_is_not_reported(self):
        for fence in ("```", "~~~", "```markdown"):
            text = RecordBuilder().walkthrough(
                id6="prb001",
                when="2026-01-01",
                body=(
                    "# Walkthrough\n\n## Summary\n\n"
                    f"Example of another record:\n\n{fence}\n- Id: other1\n{fence[:3]}\n"
                ),
                text_only=True,
            )
            self.assertEqual(_rules(self._drift(text)), [], fence)

    @pytest.mark.core
    def test_an_unfenced_misplaced_id_is_still_reported(self):
        text = RecordBuilder().walkthrough(
            id6="prb001",
            when="2026-01-01",
            body="# Walkthrough\n\n## Summary\n\nProse.\n\n- Id: other1\n",
            text_only=True,
        )
        drift = self._drift(text)
        self.assertEqual(_rules(drift), ["check.id6-outside-metadata-region"])
        self.assertIn("other1", drift[0].detail)

    @pytest.mark.core
    def test_an_id_after_a_closed_fence_is_reported(self):
        text = RecordBuilder().walkthrough(
            id6="prb001",
            when="2026-01-01",
            body="# Walkthrough\n\n## Summary\n\n```\n- Id: quoted\n```\n\n- Id: other1\n",
            text_only=True,
        )
        drift = self._drift(text)
        self.assertEqual(_rules(drift), ["check.id6-outside-metadata-region"])
        self.assertIn("other1", drift[0].detail)


class SetidLengthTests(unittest.TestCase):
    """setidlen 90noc-joc23 E-04 (catalog I-17): `check_setid_length` over a small records tree.

    THE BOUNDARY ROWS ARE THE POINT. The longest setid in the real repository is EXACTLY 24
    characters (`research-prompt-pipeline`), so the error threshold has ZERO MARGIN and the table pins
    24-conforms / 25-errors rather than testing a comfortable 26. An off-by-one (`>=` for `>`) would
    hard-fail a live record, and only these two rows catch it.

    THE CLEAN ROWS ARE LOAD-BEARING POLICY, not vacuity: a PRE-cutover artifact with a long setid must
    report NOTHING (that is what keeps the 36 grandfathered setids from turning CI red), and an
    unstamped repository must report nothing at all (the documented fail-open tier of the resolver).
    """

    def _tree(
        self,
        d,
        *,
        cutover: "str | None" = "2026-09-23",
        files=(),
        setids_policy=None,
    ):
        root = Path(d)
        cfg = root / ".aw" / "config"
        cfg.mkdir(parents=True)
        project: dict = {"schema_version": 2}
        if cutover is not None:
            project["cutovers"] = {"setid_length": cutover}
        if setids_policy is not None:
            project["setids"] = setids_policy
        (cfg / "project.json").write_text(json.dumps(project), encoding="utf-8")
        pend = root / ".aw" / "records" / "plans" / "pending"
        pend.mkdir(parents=True)
        for name, text in files:
            (pend / name).write_text(text, encoding="utf-8")
        return root

    def _plan(self, setid, date):
        return (
            f"{date.replace('-', '')}-{setid}-01-abc123-x.ipd.md",
            RecordBuilder().plan(
                title="x",
                when=date,
                id6="abc123",
                set=f"{setid} (topic)",
                order=1,
                text_only=True,
            ),
        )

    def _rules(self, drift):
        return sorted(d.rule for d in drift)

    def test_the_boundary_is_pinned_at_exactly_24_conforms_and_25_errors(self):
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[self._plan("a" * 24, "2026-09-23")])
            self.assertEqual(
                self._rules(ce.check_setid_length(root)),
                [SETID_LEN_WARN],
                "a 24-character setid must WARN, never error: the longest real setid is exactly 24, "
                "so an error here hard-fails a live record",
            )
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[self._plan("a" * 25, "2026-09-23")])
            self.assertEqual(
                self._rules(ce.check_setid_length(root)), [SETID_LEN_ERROR]
            )

    @pytest.mark.core
    def test_a_post_cutover_16_char_setid_warns(self):
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[self._plan("a" * 16, "2026-09-23")])
            drift = ce.check_setid_length(root)
            self.assertEqual(self._rules(drift), [SETID_LEN_WARN])
            self.assertIn("16 characters", drift[0].detail)

    def test_a_post_cutover_26_char_setid_errors(self):
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[self._plan("a" * 26, "2026-09-23")])
            self.assertEqual(
                self._rules(ce.check_setid_length(root)), [SETID_LEN_ERROR]
            )

    @pytest.mark.core
    def test_a_conformant_14_char_setid_reports_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[self._plan("a" * 14, "2026-09-23")])
            self.assertEqual(ce.check_setid_length(root), [])

    @pytest.mark.core
    def test_a_pre_cutover_20_char_setid_reports_nothing(self):
        """The grandfathering row. This is what keeps the existing corpus green."""
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[self._plan("a" * 20, "2026-08-01")])
            self.assertEqual(ce.check_setid_length(root), [])

    @pytest.mark.core
    def test_an_unstamped_repository_reports_nothing_at_all(self):
        """The documented fail-open tier: absent boundary -> everything grandfathered."""
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(
                d, cutover=None, files=[self._plan("a" * 26, "2026-09-23")]
            )
            self.assertEqual(ce.check_setid_length(root), [])

    @pytest.mark.core
    def test_strict_flags_a_pre_cutover_record(self):
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[self._plan("a" * 20, "2026-08-01")])
            self.assertEqual(
                self._rules(ce.check_setid_length(root, strict=True)), [SETID_LEN_WARN]
            )

    def test_strict_via_project_policy_matches_the_flag(self):
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(
                d,
                files=[self._plan("a" * 20, "2026-08-01")],
                setids_policy={"strict": True},
            )
            self.assertEqual(self._rules(ce.check_setid_length(root)), [SETID_LEN_WARN])

    def test_one_artifact_yields_ONE_finding_not_one_per_place_the_setid_appears(self):
        """The declared `- Set:` and the filename setid are one defect about one file."""
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[self._plan("a" * 25, "2026-09-23")])
            drift = ce.check_setid_length(root)
            self.assertEqual(len(drift), 1)

    def test_a_legacy_hhmm_name_is_not_read_as_a_long_setid(self):
        """`YYYYMMDD-HHMM-NN-<slug>` has no setid slot; reading `2147` as one invents findings."""
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[])
            pend = root / ".aw" / "records" / "plans" / "pending"
            (pend / "20260923-2147-01-a-legacy-plan.ipd.md").write_text(
                RecordBuilder().plan(
                    title="x", when="2026-09-23", id6="abc124", text_only=True
                ),
                encoding="utf-8",
            )
            self.assertEqual(ce.check_setid_length(root), [])

    def test_the_full_sweep_surfaces_the_rule_exactly_once_per_artifact(self):
        """It rides the once-per-full-sweep collisions seam, so a multi-type tree cannot double it."""
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[self._plan("a" * 25, "2026-09-23")])
            drift = ce.check_types(root, ["all"])
            self.assertEqual(
                [d_.rule for d_ in drift].count(SETID_LEN_ERROR),
                1,
                "the sweep must report the length rule once, not once per type enumerated",
            )

    @pytest.mark.core
    def test_a_per_type_run_does_not_run_the_length_scan(self):
        """Same contract as its `check.setid-collision` neighbour: it is a cross-tree scan."""
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[self._plan("a" * 25, "2026-09-23")])
            drift = ce.check_types(root, ["plans"])
            self.assertNotIn(SETID_LEN_ERROR, [d_.rule for d_ in drift])

    def test_a_repository_may_raise_max_length(self):
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(
                d,
                files=[self._plan("a" * 26, "2026-09-23")],
                setids_policy={"max_length": 30},
            )
            self.assertEqual(self._rules(ce.check_setid_length(root)), [SETID_LEN_WARN])

    def test_the_warn_tier_does_not_fail_the_gate_but_the_error_tier_does(self):
        from agent_workflows import artifact_core as core

        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[self._plan("a" * 16, "2026-09-23")])
            warn_drift = ce.check_setid_length(root)
        with tempfile.TemporaryDirectory() as d:
            root = self._tree(d, files=[self._plan("a" * 25, "2026-09-23")])
            err_drift = ce.check_setid_length(root)
        # A `warning` is NOT `info`, so it does set the exit code; an `error` certainly does. This row
        # exists so a later severity change is a deliberate, visible decision.
        self.assertEqual(core.drift_exit_code(warn_drift), 1)
        self.assertEqual(core.drift_exit_code(err_drift), 1)


class EntryPointTests(unittest.TestCase):
    """Which sub-checks each entry point composes, over ONE shared tree.

    ONE table replaces six tests (`test_check_content_surfaces_malformed_spec`,
    `test_no_content_validator_returns_empty`, `test_check_type_names_only`,
    `test_check_types_all_runs`, `test_unsupported_single_type`, `test_check_refs_seam_empty`). Each
    called a different entry point on the same kind of tree and asserted something about the result,
    so the ENTRY POINT is the column and the tree is shared.

    Why the table beats the six: `SUPPORTED` declares which sub-checks each type has (`plans` has
    names+content+refs, `prompts` has names only, and so on), and `check_type` composes exactly
    those. The realistic regression is a sub-check being added to or dropped from a type, which
    changes what SEVERAL entry points return. The table states the composition as data, so a
    composition change reports as one failure naming every entry point affected.

    TWO OLD TESTS WERE WEAKER THAN THEIR ROWS AND THAT IS THE MAIN GAIN. `test_check_types_all_runs`
    asserted only `assertIsInstance(drift, list)`, which no plausible bug violates; its row now pins
    the exact rule set the sweep produces over this tree, so a sub-check silently dropping out of the
    fan-out fails. `test_check_content_surfaces_malformed_spec` asserted only `len(drift) >= 1`, which
    passes whichever rule fires; its row names `attention.missing-status` and
    `attention.history-missing` exactly, because those ids are what `aw attention` routes on.

    THE EMPTY-RESULT ROWS ARE IN THE SAME TABLE, and they are the SEAM rows rather than vacuity
    filler: a type with no content validator must return `[]` rather than raising, and `check_refs` is
    a declared-but-unimplemented seam whose emptiness is a STATED cost. If either starts producing
    findings, that is a new feature to record here, not a test to loosen.
    """

    #: The shared tree: a conformant plan, a plan whose FILENAME is junk, and a spec missing its
    #: `- Status:` and its workflow history. One tree exercising three different defects is what lets
    #: every row below be a different question about the SAME input.
    TREE = (
        (f"{PLANS}/20260101-demo-01-aaa111-ok.ipd.md", _plan_text("aaa111")),
        (
            f"{PLANS}/not-a-grammar.md",
            # The defect in this file is its NAME, so its BODY is conformant (`_plan_text`), for the
            # same reason recorded on the legacy-name row in `CollisionTests`: since
            # `check.ipd-lint-diagnostic` (lintreach `54vor-paz95`) runs the real linter over the plans
            # sweep, a stub body would add a second, unrelated finding to every row below and each
            # row's expected set would then be asserting the fixture's sloppiness rather than the
            # composition it exists to pin. `draft` is retained because several rows expect
            # `check.ipd-draft-ready-to-review` from this file.
            _plan_text("bbb222", status="draft"),
        ),
        (
            f"{SPECS}/20260101-1200-01-x.spec.md",
            "# Spec: x\n\n- Author: t\n\n## Body\n\nno status here\n",
        ),
    )

    #: (case, the entry point to drive, the exact expected rule set, why this row exists)
    ENTRY_POINTS = (
        (
            "names over plans",
            ("check_names", "plans"),
            (NONCONFORMANT,),
            "THE NAME CHECK IN ISOLATION: only the junk filename is reported, and the conformant "
            "plan beside it is not. Without a clean file in the same tree, a checker that flagged "
            "every plan would pass",
        ),
        (
            "content over specs",
            ("check_content", "specs"),
            (MISSING_STATUS, HISTORY_MISSING),
            "CONTENT VALIDATION IS A DIFFERENT AXIS FROM NAMING: this spec's NAME is fine and its "
            "BODY is not. Both ids are named exactly, because the old test asserted only `len >= 1` "
            "and would have passed on any single unrelated rule; `aw attention` routes on these ids, "
            "so which one fires is the whole content of the claim",
        ),
        (
            "content over prompts, when no prompt files are present",
            ("check_content", "prompts"),
            (),
            "Empty return when no prompt files are present in the fixture tree. Prompts content "
            "validator checks prompts when present; returns `[]` when the tree holds none",
        ),
        (
            "refs over plans, a declared seam",
            ("check_refs", "plans"),
            (),
            "A STATED COST asserted so it is a decision rather than a surprise: `plans` declares a "
            "`refs` sub-check and the implementation is an EMPTY SEAM. If reference checking is ever "
            "implemented, this row SHOULD fail and be updated; it is not a licence to loosen",
        ),
        (
            "check_type over plans with names_only",
            ("check_type_names_only", "plans"),
            (NONCONFORMANT,),
            "THE `names_only` FLAG IS A COLUMN, and its content is the CONTRAST with the row below: "
            "the same type over the same tree must report ONLY the naming rule, which is what makes "
            "`aw check --names-only` a narrowing of the same pass rather than a different one",
        ),
        (
            "check_type over plans, fully composed",
            ("check_type", "plans"),
            (NONCONFORMANT, DRAFT_READY),
            "THE CONTRAST ROW: without `names_only` the content sub-check also runs, and this tree's "
            "junk-named plan is additionally a `draft` with no remaining placeholders, so the "
            "advisory fires too. Adjacency to the row above is what states that the flag SUBTRACTS "
            "content checking rather than switching pass",
        ),
        (
            "check_type over an unsupported type",
            ("check_type", "bogus"),
            (TYPE_UNSUPPORTED,),
            "AN UNKNOWN TYPE IS A FINDING, NOT AN EMPTY RESULT, when asked for DIRECTLY: `aw check "
            "bogus` must tell the user their type does not exist rather than silently reporting a "
            "clean tree, which reads as 'checked and fine'",
        ),
        (
            "check_types over the unsupported type",
            ("check_types", ("bogus",)),
            (),
            "THE SAME UNKNOWN TYPE IS SKIPPED SILENTLY in the FAN-OUT, which is the opposite answer "
            "to the row above and is why both belong here. The fan-out passes `_from_all=True`, so "
            "an unsupported member of a list cannot poison a multi-type sweep. Two entry points, two "
            "deliberate answers; no single-entry-point test can state the difference",
        ),
        (
            "the full sweep over every type",
            ("check_types", ("all",)),
            (NONCONFORMANT, DRAFT_READY, MISSING_STATUS, HISTORY_MISSING),
            "THE WHOLE COMPOSITION AT ONCE, and the row that replaces an assertion of "
            "`isinstance(drift, list)` (which no plausible bug violates). Every defect in the tree "
            "must surface here exactly once: the junk name, the draft advisory, and both spec content "
            "rules. A sub-check silently dropping out of the fan-out fails this row and nothing else",
        ),
        (
            "an explicit two-type sweep",
            ("check_types", ("plans", "specs")),
            (
                NONCONFORMANT,
                DRAFT_READY,
                MISSING_STATUS,
                HISTORY_MISSING,
                COLLISIONS_NOT_CHECKED,
            ),
            "NAMING THE TYPES MUST EQUAL `['all']` HERE, since this tree holds only plans and specs - "
            "EXCEPT for the one rule that distinguishes them, which is the whole point of comparing "
            "this row with the sweep row above. `all` is a SENTINEL expanding to the supported types, "
            "and its documented extra is the cross-tree COLLISION pass. A named-type run does NOT run "
            "that pass, so (IPD 33tem-rom28 E-06) it must SAY so rather than render an unqualified clean: "
            "before that notice existed, `aw check research` reported `errors 0 warnings 0` and exited "
            "0 over a tree that held a real id6 collision. The notice is `info`, so it adds a line to "
            "the report WITHOUT failing the gate; the sweep row above must never carry it, because "
            "the sweep really does check",
        ),
    )

    def test_each_entry_point_composes_exactly_its_declared_sub_checks(self):
        wrong = []
        for case, call, expected, why in self.ENTRY_POINTS:
            with _tree(self.TREE) as root:
                fn, arg = call
                if fn == "check_names":
                    drift = ce.check_names(root, arg)
                elif fn == "check_content":
                    drift = ce.check_content(root, arg)
                elif fn == "check_refs":
                    drift = ce.check_refs(root, arg)
                elif fn == "check_type":
                    drift = ce.check_type(root, arg)
                elif fn == "check_type_names_only":
                    drift = ce.check_type(root, arg, names_only=True)
                else:
                    drift = ce.check_types(root, list(arg))
            if _rules(drift) != sorted(expected):
                wrong.append(
                    f"  {case} ({fn}({arg!r})):\n"
                    f"    - expected {sorted(expected)!r}, got {_counts(drift)}\n"
                    f"    this row exists because: {why}"
                )
        self.assertEqual(
            wrong,
            [],
            f"{len(wrong)} of {len(self.ENTRY_POINTS)} entry points composed the wrong sub-checks "
            "over ONE shared tree. `SUPPORTED` declares which sub-checks each type has and "
            "`check_type` composes exactly those, so read the grouping: every row losing "
            "`check.name-nonconformant` means the name sub-check left the composition rather than "
            "the grammar changing; the two SWEEP rows disagreeing means `['all']` stopped being a "
            "sentinel over `SUPPORTED`; the two UNSUPPORTED-TYPE rows agreeing means the "
            "direct-versus-fan-out distinction was lost, so either `aw check bogus` reports a clean "
            "tree for a type that does not exist, or one bad member poisons a multi-type sweep. FIX: "
            "an entry point reporting FEWER rules than its row is a check that stopped running while "
            f"still appearing to pass.\n" + "\n".join(wrong),
        )


class RetiredAndIgnoredScopeTests(unittest.TestCase):
    """WHICH FILES the engine looks at: retired artifacts and ignored directories.

    ONE table replaces three tests (`test_is_retired_helper`, `test_check_ignores_retired_by_default`,
    `test_check_includes_retired_when_requested`). All three used one tree of active-plus-retired
    artifacts; two called a check with and without `include_retired`, and the third asked the
    `is_retired` predicate about six paths one assertion at a time.

    THE `include_retired` FLAG IS A COLUMN, which is what makes this one table: the SAME malformed
    file must be invisible by default and reported when asked for, and only adjacent columns state
    that. Split apart, a change that dropped retirement filtering entirely would leave the
    include-retired test green and read as one unrelated new failure.

    THE PREDICATE ROWS AND THE CHECK ROWS SHARE THE TABLE because they must agree: `is_retired` is
    what `_iter_type_files` filters on, so a path the predicate misjudges is a file the checks
    silently include or exclude. The old helper test asserted six paths with six bare assertions and
    no message, so a failure named a boolean and not a path; each is now a row saying WHY that path is
    (or is not) retired, distinguishing the two independent mechanisms: the DIRECTORY segment
    (`executed/`, `done/`) and the frontmatter STATUS (`implemented`, `done`).

    THE ACTIVE ROWS ARE IN THE SAME TABLE and they are load-bearing: a predicate returning True
    unconditionally would make every check blind to the whole tree while satisfying every retired row.
    """

    #: Retired-or-not rows: (case, relative path, text, expected `is_retired`, why this row exists)
    ARTIFACTS = (
        (
            "an approved plan in pending/",
            f"{PLANS}/20260101-demo-01-aaa111-active.ipd.md",
            # CONFORMANT, because the SCOPES rows below assert that the default scope over this tree
            # reports ZERO findings ("the state a maintainer expects `aw check` to report on a healthy
            # tree"). A stub body would make that claim false through
            # `check.ipd-lint-diagnostic` (lintreach `54vor-paz95`), which is the one active plan the default
            # scope actually lints.
            _plan_text("aaa111", setid="demo"),
            False,
            "THE ACTIVE BASELINE: live work must be CHECKED. A predicate returning True here makes "
            "every check blind to the tree while satisfying every retired row below",
        ),
        (
            "a badly-named plan in executed/",
            ".aw/records/plans/executed/bad-name-executed.md",
            RecordBuilder().plan(
                title="executed",
                id6="eee111",
                status="executed",
                set="demo",
                body="## Goal\n\nx",
                text_only=True,
            ),
            True,
            "RETIREMENT BY DIRECTORY SEGMENT. This is the load-bearing case for the whole feature: "
            "AGENTS.md FORBIDS editing a plan already in `executed/`, so flagging its filename would "
            "demand a fix that is not permitted. Retired history is read-only, so it is not linted "
            "by default",
        ),
        (
            "an approved spec",
            f"{SPECS}/20260101-spact1-01-spact1-active.spec.md",
            _spec_text("spact1", setid="spact1", status="approved"),
            False,
            "the active case for a type with NO disposition directories at all: specs live in one "
            "flat directory, so their retirement can only come from the STATUS. This row is the "
            "counterpart that proves an ordinary spec is not caught by that",
        ),
        (
            "a spec whose Status is `implemented`",
            f"{SPECS}/20260101-1200-02-done.spec.md",
            _spec_text("spdon1", setid="demo", status="implemented"),
            True,
            "RETIREMENT BY FRONTMATTER STATUS, the SECOND and independent mechanism. It is what "
            "covers a flat tree, and `implemented` is a spec-only spelling that appears in no "
            "directory name, so a path-only predicate would miss it entirely",
        ),
        (
            "a backlog item in open/",
            ".aw/records/backlog/open/20260101-bkl111-01-bkl111-open.backlog.md",
            lambda root, rel: RecordBuilder(root).materialize(
                "backlog",
                id6="bkl111",
                fields={
                    "status": "open",
                    "set": "bkl111",
                    "priority": "high",
                    "work_kind": "feature",
                    "summary": "Open",
                    "created_day": "2026-01-01",
                },
                body="# Backlog: Open\n\n## Detail\n\nx\n",
                destination=rel,
            ),
            False,
            "the active case for the third tree shape, whose disposition directories are STATUS "
            "names. `open/` must not be mistaken for a retirement segment",
        ),
        (
            "a backlog item in done/",
            ".aw/records/backlog/done/20260101-bkl222-01-bkl222-done.backlog.md",
            lambda root, rel: RecordBuilder(root).materialize(
                "backlog",
                id6="bkl222",
                fields={
                    "status": "done",
                    "set": "bkl222",
                    "priority": "high",
                    "work_kind": "feature",
                    "summary": "Done",
                    "created_day": "2026-01-01",
                },
                body="# Backlog: Done\n\n## Detail\n\nx\n",
                destination=rel,
            ),
            True,
            "THE OVERLAP ROW: `done` is BOTH a directory segment and a status, so this path is "
            "retired by either mechanism. Kept because it is the shape most likely to be "
            "accidentally excluded when one of the two mechanisms is refactored, and it is also why "
            "the retired-status set and the retired-path set are not identical",
        ),
    )

    #: Scope rows: (case, the check to drive, whether `include_retired` is passed, the exact expected
    #: rule set, why this row exists)
    SCOPES = (
        (
            "names over plans, retired excluded (the default)",
            "names",
            False,
            (),
            "THE DEFAULT SCOPE, and the whole point of the feature: the `executed/` plan's filename "
            "is junk and must NOT be reported, because the only available fix is a commit AGENTS.md "
            "forbids. A finding nobody may act on is worse than no finding",
        ),
        (
            "names over plans with include_retired=True",
            "names",
            True,
            (NONCONFORMANT,),
            "THE OPT-IN, which is the other half of the same claim: the file IS nonconformant and an "
            "auditor asking for retired artifacts must be told. Adjacency to the row above states "
            "that retirement filters VISIBILITY and not the grammar, which neither row can state "
            "alone",
        ),
        (
            "the full sweep, retired excluded",
            "all",
            False,
            (),
            "THE DEFAULT SCOPE ACROSS EVERY TYPE AT ONCE: this tree holds a malformed plan, a "
            "malformed spec, and a done backlog item, all retired, plus three active artifacts that "
            "are clean. Zero findings is therefore a strong claim and it is the state a maintainer "
            "expects `aw check` to report on a healthy tree with history in it",
        ),
    )

    #: The shared tree for both tables, built from `ARTIFACTS` so the predicate rows and the scope
    #: rows cannot drift apart.
    def _tree(self):
        return _tree([(rel, text) for _c, rel, text, _e, _w in self.ARTIFACTS])

    def test_is_retired_and_the_default_scope_agree_about_every_artifact(self):
        wrong = []
        active_row_broken = False
        with self._tree() as root:
            for case, rel, _text, expected, why in self.ARTIFACTS:
                actual = ce.is_retired(root / rel)
                if actual is not expected:
                    if expected is False:
                        active_row_broken = True
                    wrong.append(
                        f"  is_retired: {case} ({rel}):\n"
                        f"    - expected {expected}, got {actual}\n"
                        f"    this row exists because: {why}"
                    )
            for case, which, include, expected, why in self.SCOPES:
                if which == "names":
                    drift = ce.check_names(root, "plans", include_retired=include)
                else:
                    drift = ce.check_types(root, ["all"], include_retired=include)
                if _rules(drift) != sorted(expected):
                    wrong.append(
                        f"  scope: {case}:\n"
                        f"    - expected {sorted(expected)!r}, got {_counts(drift)}\n"
                        f"    this row exists because: {why}"
                    )
        total = len(self.ARTIFACTS) + len(self.SCOPES)
        note = ""
        if active_row_broken:
            note = (
                " NOTE: an ACTIVE row is among the failures, so `is_retired` is now claiming live "
                "work is retired. That makes every check BLIND to the artifacts it exists to "
                "validate while every retired row still passes, which is the quietest possible "
                "failure of this engine."
            )
        self.assertEqual(
            wrong,
            [],
            f"{len(wrong)} of {total} retirement rows were wrong.{note} `is_retired` is what "
            "`_iter_type_files` filters on, so the predicate rows and the scope rows are ONE "
            "mechanism seen twice and must agree. Read the grouping: every DIRECTORY row failing "
            "while the STATUS rows pass means the retired-path segment set changed (and vice versa "
            "for the frontmatter set); a SCOPE row failing while every predicate row passes means "
            "the filter stopped being applied at the iteration seam even though the predicate is "
            "still correct. FIX: an under-reporting default scope hides real findings, while an "
            "over-reporting one demands edits to `executed/` plans that AGENTS.md forbids, so check "
            f"WHICH direction moved before changing anything.\n" + "\n".join(wrong),
        )

    def test_ignored_directories_are_invisible_to_every_entry_point(self):
        """Kept separate: ONE tree checked through FOUR entry points at once IS the claim.

        The property is that a `tmp/` path is invisible to names, content, collisions, AND the full
        sweep, so a row per entry point would let three pass while one leaks. It is also a
        cross-cutting NEGATIVE over locations rather than a per-fixture rule expectation: nothing may
        mention `tmp`, whatever rule it would have been.

        Two ignored locations are covered deliberately: a top-level `tmp/`, and a `tmp/` nested INSIDE
        a records tree, which is the one a directory-name filter catches but a prefix filter does not.
        """
        with _tree(
            [
                # Invalid files in an ignored top-level directory.
                (
                    "tmp/bad-nonconformant.ipd.md",
                    RecordBuilder().plan(
                        id6="aaa111",
                        status="draft",
                        body="## Goal\n\nx",
                        text_only=True,
                    ),
                ),
                ("tmp/bad-spec.spec.md", "# Spec: bad\n\nno frontmatter\n"),
                # An invalid file in an ignored subdirectory UNDER a records tree.
                (
                    ".aw/records/plans/tmp/bad-sub-tmp.ipd.md",
                    RecordBuilder().plan(
                        id6="ccc333",
                        raw_fields={"Status": "invalid-status"},
                        text_only=True,
                    ),
                ),
                # A valid conformant plan that must still be seen. Built with `_plan_text` rather than
                # inline, because "conformant" now has to be TRUE: `check.ipd-lint-diagnostic`
                # (lintreach `54vor-paz95`) runs the real linter over the plans sweep, and the inline stub
                # this row used to carry tripped 20 `IPD-*` diagnostics, which made the row fail while
                # claiming the finding came from the ignored `tmp/` tree.
                (
                    f"{PLANS}/20260101-demo-02-bbb222-valid.ipd.md",
                    _plan_text("bbb222", setid="demo"),
                ),
            ]
        ) as root:
            for label, drift in (
                ("check_names", ce.check_names(root, "plans")),
                ("check_content", ce.check_content(root, "plans")),
                ("check_collisions", ce.check_collisions(root)),
                ("check_types(['all'])", ce.check_types(root, ["all"])),
            ):
                leaked = [d for d in drift if "tmp" in d.location]
                self.assertEqual(
                    leaked,
                    [],
                    f"{label} looked inside an ignored directory and reported "
                    f"{[(d.rule, d.location) for d in leaked]!r}; ignored paths are scratch space, so a "
                    "finding there is noise a user cannot act on and did not ask for",
                )


@pytest.mark.core
class DynamicCutoverCheckEngineTests(unittest.TestCase):
    """Plan 84hec-pum54: tests for dynamic cutovers in check_engine."""

    def test_deprecated_aliases_remain_accessible(self):
        self.assertEqual(ce.SPEC_ID6_CUTOVER_DATE, "20260828")
        self.assertEqual(ce.CARRIER_CUTOVER_DATE, "20260919")

    def test_check_names_honors_dynamic_spec_id6_cutover(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg_dir = root / ".aw" / "config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "project.json").write_text(
                json.dumps({"cutovers": {"spec_id6": "2026-09-10"}}),
                encoding="utf-8",
            )
            specs_dir = root / ".aw" / "records" / "specs"
            specs_dir.mkdir(parents=True)
            # 20260828 would be flagged under static cutover, but under dynamic 2026-09-10 it is grandfathered
            (specs_dir / "20260828-1200-01-legacy.spec.md").write_text(
                RecordBuilder().spec(status="draft", text_only=True), encoding="utf-8"
            )
            drift = ce.check_names(root, "specs")
            self.assertEqual(drift, [])

            # A spec at or after the dynamic cutover date is flagged
            (specs_dir / "20260910-1200-01-post.spec.md").write_text(
                RecordBuilder().spec(status="draft", text_only=True), encoding="utf-8"
            )
            drift2 = ce.check_names(root, "specs")
            self.assertEqual(len(drift2), 1)
            self.assertEqual(drift2[0].rule, "check.name-nonconformant")

    def test_carrier_severity_honors_dynamic_carrier_cutover(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg_dir = root / ".aw" / "config"
            cfg_dir.mkdir(parents=True)
            plan_path = RecordBuilder(root).plan(when="2026-09-15")
            plan_text = plan_path.read_text(encoding="utf-8")

            # When dynamic cutover is 2026-09-18, plan is grandfathered -> info
            (cfg_dir / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "metadata_schema": 2,
                        "cutovers": {"carrier_obligations": "2026-09-18"},
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(
                ce.carrier_severity_for_plan(
                    plan_text, repo_root=root, plan_path=plan_path
                ),
                "info",
            )

            # When dynamic cutover is 2026-09-10, plan is post-cutover -> error
            (cfg_dir / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "metadata_schema": 2,
                        "cutovers": {"carrier_obligations": "2026-09-10"},
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(
                ce.carrier_severity_for_plan(
                    plan_text, repo_root=root, plan_path=plan_path
                ),
                "error",
            )


class CheckIpdLintReachTerminalTreeTests(unittest.TestCase):
    """IPD-M105 reachability from check_ipd_lint_reach into the terminal tree (plan 76cap-nuy42 E-04)."""

    def test_check_ipd_lint_reach_finds_post_cutover_plan_in_executed(self):
        """A post-cutover plan with to-review status in executed/ is reported with check.ipd-lint-diagnostic naming IPD-M105."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exec_dir = root / ".aw" / "records" / "plans" / "executed"
            exec_dir.mkdir(parents=True)

            # Post-cutover plan with mismatched status (to-review in executed/)
            post_offender = exec_dir / "20260925-sample-01-abc123-bad.ipd.md"
            post_offender.write_text(
                RecordBuilder().plan(
                    title="Bad",
                    when="2026-09-25",
                    status="to-review",
                    id6="abc123",
                    text_only=True,
                ),
                encoding="utf-8",
            )

            # Pre-cutover plan (suppressed by cutover gate)
            pre_legacy = exec_dir / "20260701-sample-01-def456-leg.ipd.md"
            pre_legacy.write_text(
                RecordBuilder().plan(
                    title="Leg",
                    when="2026-07-01",
                    id6="def456",
                    raw_fields={"Status": "EXECUTED"},
                    text_only=True,
                ),
                encoding="utf-8",
            )

            # Matching post-cutover plan (clean)
            post_clean = exec_dir / "20260925-sample-01-ghi789-clean.ipd.md"
            post_clean.write_text(
                RecordBuilder().plan(
                    title="Clean",
                    when="2026-09-25",
                    status="executed",
                    id6="ghi789",
                    text_only=True,
                ),
                encoding="utf-8",
            )

            drifts = ce.check_ipd_lint_reach(root)
            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule, "check.ipd-lint-diagnostic")
            self.assertIn("IPD-M105", drifts[0].detail)
            self.assertIn("20260925-sample-01-abc123-bad.ipd.md", drifts[0].location)

            # Cross-surface agreement (F-6): the set of files check_ipd_lint_reach reports
            # equals the set ipd_lint.lint_file errors on.
            from agent_workflows import ipd_lint

            lint_error_files = set()
            for p in (post_offender, pre_legacy, post_clean):
                res = ipd_lint.lint_file(p)
                if res.disposition == "error":
                    lint_error_files.add(str(p))

            check_error_files = {d.location for d in drifts}
            self.assertEqual(check_error_files, lint_error_files)
            self.assertEqual(check_error_files, {str(post_offender)})


@pytest.mark.core
class CarrierObligationWalkthroughRefusalTests(unittest.TestCase):
    """Walkthrough paths are refused as Carrier-Evidence in evaluate_carrier_obligation (plan 55nuj-zit85 E-03/E-04)."""

    def test_walkthrough_live_path_refused(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            wt_dir = root / ".aw" / "records" / "walkthroughs"
            wt_dir.mkdir(parents=True)
            wt_file = wt_dir / "20260901-sample-01-abc123-walkthrough.walkthrough.md"
            wt_file.write_text("# Walkthrough\n", encoding="utf-8")

            rel_path = ".aw/records/walkthroughs/20260901-sample-01-abc123-walkthrough.walkthrough.md"
            ob = ce.CarrierObligation(
                "question", "OQ-01", 10, {"Carrier-Evidence": rel_path}
            )
            verdict = ce.evaluate_carrier_obligation(root, ob)

            self.assertFalse(verdict.legitimate)
            self.assertEqual(verdict.severity, "error")
            self.assertIn("cites a walkthrough", verdict.reason)
            self.assertIn("tracked=False", verdict.reason)
            self.assertNotIn("untracked", verdict.reason)

    def test_walkthrough_legacy_path_refused(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rel_path = ".agents/docs/walkthroughs/20260901-sample-01-abc123-walkthrough.walkthrough.md"
            ob = ce.CarrierObligation(
                "question", "OQ-01", 10, {"Carrier-Evidence": rel_path}
            )
            verdict = ce.evaluate_carrier_obligation(root, ob)

            self.assertFalse(verdict.legitimate)
            self.assertEqual(verdict.severity, "error")
            self.assertIn("cites a walkthrough", verdict.reason)
            self.assertIn("tracked=False", verdict.reason)

    def test_non_walkthrough_in_tree_artifact_satisfied(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plans_dir = root / ".aw" / "records" / "plans" / "executed"
            plans_dir.mkdir(parents=True)
            plan_file = plans_dir / "20260901-sample-01-abc123-test.ipd.md"
            plan_file.write_text("# IPD\n", encoding="utf-8")

            rel_path = (
                ".aw/records/plans/executed/20260901-sample-01-abc123-test.ipd.md"
            )
            ob = ce.CarrierObligation(
                "question", "OQ-01", 10, {"Carrier-Evidence": rel_path}
            )
            verdict = ce.evaluate_carrier_obligation(root, ob)

            self.assertTrue(verdict.legitimate)
            self.assertEqual(verdict.severity, "ok")
            self.assertIn("satisfied by resolvable evidence", verdict.reason)


class CarrierDischargedRemedyTests(unittest.TestCase):
    """Behavioral tests for discharged carrier remedy (plan 55daf-xan46 E-02, E-07)."""

    def _setup_scratch_repo(self, td: str) -> Path:
        root = Path(td)
        bk_dir = root / ".aw" / "records" / "backlog" / "done"
        bk_dir.mkdir(parents=True, exist_ok=True)
        (bk_dir / "20260101-backlog-01-bk0001-sample.backlog.md").write_text(
            RecordBuilder().backlog(
                id6="bk0001",
                status="done",
                priority="medium",
                work_kind="chore",
                text_only=True,
            ),
            encoding="utf-8",
        )

        pl_exec_dir = root / ".aw" / "records" / "plans" / "executed"
        pl_exec_dir.mkdir(parents=True, exist_ok=True)
        (pl_exec_dir / "20260101-plans-01-pl0001-sample.ipd.md").write_text(
            RecordBuilder().plan(id6="pl0001", status="executed", text_only=True),
            encoding="utf-8",
        )

        pl_sup_dir = root / ".aw" / "records" / "plans" / "superseded"
        pl_sup_dir.mkdir(parents=True, exist_ok=True)
        (pl_sup_dir / "20260101-plans-01-pl0002-sample.ipd.md").write_text(
            RecordBuilder().plan(id6="pl0002", status="superseded", text_only=True),
            encoding="utf-8",
        )

        # Shared id6: one done backlog and one live to-review plan
        (bk_dir / "20260101-backlog-01-sh0001-shared.backlog.md").write_text(
            RecordBuilder().backlog(
                id6="sh0001",
                status="done",
                priority="medium",
                work_kind="chore",
                text_only=True,
            ),
            encoding="utf-8",
        )
        pl_pend_dir = root / ".aw" / "records" / "plans" / "pending"
        pl_pend_dir.mkdir(parents=True, exist_ok=True)
        (pl_pend_dir / "20260101-plans-01-sh0001-shared.ipd.md").write_text(
            RecordBuilder().plan(id6="sh0001", status="to-review", text_only=True),
            encoding="utf-8",
        )
        return root

    @pytest.mark.core
    def test_case_1_done_backlog_carrier_suggests_carrier_evidence_and_warns_declined(
        self,
    ):
        """Case 1: Carrier: bk0001 (done) suggests - Carrier-Evidence: <path> and warns against Carrier-Declined."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_scratch_repo(td)
            carrier_index = ce._carrier_index(root)
            ob = ce.CarrierObligation(
                "deferred", "deferred row 1", 1, {"Carrier": "bk0001"}
            )
            verdict = ce.evaluate_carrier_obligation(
                root, ob, carrier_index=carrier_index
            )

            self.assertFalse(verdict.legitimate)
            self.assertEqual(verdict.severity, "info")
            self.assertEqual(verdict.rule, "check.ipd-carrier-finished-unverified")
            expected_line = "- Carrier-Evidence: .aw/records/backlog/done/20260101-backlog-01-bk0001-sample.backlog.md"
            self.assertIn(expected_line, verdict.reason)
            self.assertIn("Carrier-Declined", verdict.reason)
            self.assertIn(expected_line, verdict.fixes[0])

    @pytest.mark.core
    def test_case_2_executed_plan_carrier_suggests_carrier_evidence_and_warns_declined(
        self,
    ):
        """Case 2: Carrier: pl0001 (executed) suggests - Carrier-Evidence: <path> and warns against Carrier-Declined."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_scratch_repo(td)
            carrier_index = ce._carrier_index(root)
            ob = ce.CarrierObligation(
                "deferred", "deferred row 2", 2, {"Carrier": "pl0001"}
            )
            verdict = ce.evaluate_carrier_obligation(
                root, ob, carrier_index=carrier_index
            )

            self.assertFalse(verdict.legitimate)
            self.assertEqual(verdict.severity, "info")
            self.assertEqual(verdict.rule, "check.ipd-carrier-finished-unverified")
            expected_line = "- Carrier-Evidence: .aw/records/plans/executed/20260101-plans-01-pl0001-sample.ipd.md"
            self.assertIn(expected_line, verdict.reason)
            self.assertIn("Carrier-Declined", verdict.reason)
            self.assertIn(expected_line, verdict.fixes[0])

    @pytest.mark.core
    def test_case_3_pasting_suggestion_resolves_for_both_arms(self):
        """Case 3: Pasting the suggestion from case 1 and case 2 resolves legitimate=True, path='SATISFIED'."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_scratch_repo(td)
            carrier_index = ce._carrier_index(root)

            ob1 = ce.CarrierObligation(
                "deferred", "deferred row 1", 1, {"Carrier": "bk0001"}
            )
            v1 = ce.evaluate_carrier_obligation(root, ob1, carrier_index=carrier_index)
            lines1 = [
                line.strip()
                for line in v1.reason.splitlines()
                if line.strip().startswith("- Carrier-Evidence:")
            ]
            if lines1:
                path1 = lines1[0].split(":", 1)[1].strip()
            else:
                path1 = ".aw/records/backlog/done/20260101-backlog-01-bk0001-sample.backlog.md"
            ob1_ev = ce.CarrierObligation(
                "deferred", "deferred row 1", 1, {"Carrier-Evidence": path1}
            )
            res1 = ce.evaluate_carrier_obligation(root, ob1_ev)
            self.assertTrue(res1.legitimate)
            self.assertEqual(res1.path, "SATISFIED")

            ob2 = ce.CarrierObligation(
                "deferred", "deferred row 2", 2, {"Carrier": "pl0001"}
            )
            v2 = ce.evaluate_carrier_obligation(root, ob2, carrier_index=carrier_index)
            lines2 = [
                line.strip()
                for line in v2.reason.splitlines()
                if line.strip().startswith("- Carrier-Evidence:")
            ]
            if lines2:
                path2 = lines2[0].split(":", 1)[1].strip()
            else:
                path2 = (
                    ".aw/records/plans/executed/20260101-plans-01-pl0001-sample.ipd.md"
                )
            ob2_ev = ce.CarrierObligation(
                "deferred", "deferred row 2", 2, {"Carrier-Evidence": path2}
            )
            res2 = ce.evaluate_carrier_obligation(root, ob2_ev)
            self.assertTrue(res2.legitimate)
            self.assertEqual(res2.path, "SATISFIED")

    @pytest.mark.core
    def test_case_4_superseded_plan_carrier_keeps_generic_remedy(self):
        """Case 4: Carrier: pl0002 (superseded) keeps generic fixes and no Carrier-Evidence suggestion."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_scratch_repo(td)
            carrier_index = ce._carrier_index(root)
            ob = ce.CarrierObligation(
                "deferred", "deferred row 4", 4, {"Carrier": "pl0002"}
            )
            verdict = ce.evaluate_carrier_obligation(
                root, ob, carrier_index=carrier_index
            )

            self.assertFalse(verdict.legitimate)
            self.assertEqual(verdict.severity, "error")
            self.assertIn("hand it off:", verdict.fixes[0])
            self.assertNotIn("- Carrier-Evidence: ", verdict.reason)
            self.assertNotIn("- Carrier-Evidence: .aw", verdict.fixes[0])

    @pytest.mark.core
    def test_case_5_shared_id6_with_live_and_done_owner_short_circuits_to_handoff(self):
        """Case 5: Carrier: sh0001 (one done, one live) resolves legitimate=True, path='HANDOFF'."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_scratch_repo(td)
            carrier_index = ce._carrier_index(root)
            ob = ce.CarrierObligation(
                "deferred", "deferred row 5", 5, {"Carrier": "sh0001"}
            )
            verdict = ce.evaluate_carrier_obligation(
                root, ob, carrier_index=carrier_index
            )

            self.assertTrue(verdict.legitimate)
            self.assertEqual(verdict.path, "HANDOFF")

    @pytest.mark.core
    def test_case_6_evaluate_durable_carrier_end_to_end(self):
        """Case 6: evaluate_durable_carrier carries the suggestion in Drift.detail and Drift.recovery."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_scratch_repo(td)
            carrier_index = ce._carrier_index(root)
            plan_text = RecordBuilder().plan(
                title="Test",
                when="2026-09-26",
                id6="pl9999",
                body="## Deferred / out of scope (with reason)\n- Obligation 1\n  - Carrier: pl0001",
                raw_fields={"Status": "pending"},
                text_only=True,
            )
            plan_path = (
                root
                / ".aw"
                / "records"
                / "plans"
                / "pending"
                / "20260926-sample-01-pl9999-sample.ipd.md"
            )
            drifts = ce.evaluate_durable_carrier(
                root,
                plan_path=plan_path,
                plan_text=plan_text,
                carrier_index=carrier_index,
            )
            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule, "check.ipd-carrier-finished-unverified")
            self.assertEqual(drifts[0].severity, "info")
            expected_line = "- Carrier-Evidence: .aw/records/plans/executed/20260101-plans-01-pl0001-sample.ipd.md"
            self.assertIn(expected_line, drifts[0].detail)
            self.assertIn(expected_line, drifts[0].recovery)

    def test_companion_backend_fixture_generic_remedy_non_raising(self):
        """E-07 (updated by 55gam-fin80 E-03): companion backend fixture does not raise and emits logical .aw/records/... remedy."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            cfg_dir = repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "preset": "public-target-private-companion",
                        "records_backend": "companion",
                    }
                ),
                encoding="utf-8",
            )
            comp_records = Path(f"{repo.resolve()}.aw") / "records"
            comp_plans = comp_records / "plans" / "executed"
            comp_plans.mkdir(parents=True)
            (comp_plans / "20260101-plans-01-pl0001-sample.ipd.md").write_text(
                RecordBuilder().plan(id6="pl0001", status="executed", text_only=True),
                encoding="utf-8",
            )
            pend_dir = comp_records / "plans" / "pending"
            pend_dir.mkdir(parents=True)
            plan_path = pend_dir / "20260926-sample-01-pl9999-sample.ipd.md"
            plan_path.write_text(
                RecordBuilder().plan(
                    title="Test",
                    when="2026-09-26",
                    id6="pl9999",
                    body="## Deferred / out of scope (with reason)\n- Obligation 1\n  - Carrier: pl0001",
                    raw_fields={"Status": "pending"},
                    text_only=True,
                ),
                encoding="utf-8",
            )
            from agent_workflows import selectors

            selectors._record_dirs_cached.cache_clear()

            # Driven through check_content so the bare except is in the path
            drifts = ce.check_content(repo, "plans")
            finished_drifts = [
                d for d in drifts if d.rule == "check.ipd-carrier-finished-unverified"
            ]
            self.assertEqual(len(finished_drifts), 1)
            self.assertEqual(finished_drifts[0].severity, "info")
            self.assertIn(
                "carrier pl0001 finished (executed)",
                finished_drifts[0].detail,
            )
            self.assertIn(
                "- Carrier-Evidence: .aw/records/plans/executed/20260101-plans-01-pl0001-sample.ipd.md",
                finished_drifts[0].detail,
            )
            self.assertNotIn(str(comp_records), finished_drifts[0].detail)

    @pytest.mark.core
    def test_case_7_mixed_finished_and_uncarried_carrier_rows_split_into_two_drifts(
        self,
    ):
        """E-08: single pending plan with BOTH a finished carrier row and an uncarried/abandoned row
        emits TWO Drifts: check.ipd-carrier-finished-unverified at info and
        check.ipd-uncarried-obligation at error, and aw check plans exits 1."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_scratch_repo(td)
            cfg = root / ".aw" / "config"
            cfg.mkdir(parents=True, exist_ok=True)
            (cfg / "project.json").write_text(
                json.dumps({"cutovers": {"carrier_obligations": "20260901"}}),
                encoding="utf-8",
            )
            plan_path = (
                root
                / ".aw"
                / "records"
                / "plans"
                / "pending"
                / "20260926-sample-01-pl9999-sample.ipd.md"
            )
            plan_text = RecordBuilder().plan(
                title="Mixed",
                when="2026-09-26",
                id6="pl9999",
                body="## Deferred / out of scope (with reason)\n- Row 1 finished\n  - Carrier: pl0001\n- Row 2 uncarried\n  - Carrier: pl0002",
                raw_fields={"Status": "pending"},
                text_only=True,
            )
            plan_path.write_text(plan_text, encoding="utf-8")
            carrier_index = ce._carrier_index(root)
            drifts = ce.evaluate_durable_carrier(
                root,
                plan_path=plan_path,
                plan_text=plan_text,
                carrier_index=carrier_index,
            )
            self.assertEqual(len(drifts), 2)
            rules = {d.rule: d.severity for d in drifts}
            self.assertEqual(
                rules,
                {
                    "check.ipd-carrier-finished-unverified": "info",
                    "check.ipd-uncarried-obligation": "error",
                },
            )
            from agent_workflows import artifact_core as _core

            self.assertEqual(_core.drift_exit_code(drifts), 1)


class NameIdentityDriftTests(unittest.TestCase):
    """Behavioral coverage for check_name_identity's `drift` bucket (findtier 16juk-rab15 E-01/E-04).

    Before commit 19313eed deleted `tests/test_name_identity_report.py` (585 lines), that module
    held coverage for `check_engine.check_name_identity`'s four buckets. The `drift` bucket is the
    ONLY one of the rule's four buckets with no live member on this tree (so a fixture is the
    only possible coverage), and disabling the branch was measured to leave the whole suite green.

    THE CENSUS (backlog 97her-cus58 sweep):
    36 fixtures across 14 modules currently declare a `- Set:` contradicting their own filename.
    The large majority are harmless because their module asserts nothing about setid resolution,
    and plan 16juk-rab15 deliberately corrects only `tests/test_find_filters.py`'s four.

    TWO CLASSES MUST NOT BE "FIXED" BY FUTURE SWEEPS:
    1. Deliberate legacy-name traps: `tests/test_check_engine.py`'s
       `20260101-1357-01-assess-bugs.ipd.md` row in `CollisionTests` is a legacy
       `YYYYMMDD-HHMM-NN-<slug>` name whose HHMM occupies the setid segment ON PURPOSE
       (its `why` explains the mass-flagging trap, and its expected set already contains
       `check.identity-absent-from-name` twice).
    2. Orchestrator fixtures whose setid differs by construction:
       `tests/test_orchestrator_shape_composed.py`'s `_make_orchestrator_doc` emits
       `- Set: set{id6}` while its files are named `20260924-setgod-00-god001-good.ipd.md`,
       so the mismatch is generated by the helper's own formula and is incidental to a
       shape-gate test that never resolves a Set.
    """

    def test_name_identity_reports_drift_when_modern_filename_setid_differs_from_declared_set(
        self,
    ):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _plan_text("aaa111", setid="topic")(
                root, f"{PLANS}/20260927-demo-01-aaa111-p.ipd.md"
            )
            drift = ce.check_name_identity(root)
            self.assertEqual(
                [d.rule for d in drift],
                ["check.identity-absent-from-name"],
            )
            self.assertIn("[drift]", drift[0].detail)
            self.assertIn("Set: topic", drift[0].detail)


class CarrierEvidencePlanAndSpecDisposition(unittest.TestCase):
    """Pin SATISFIED Carrier-Evidence plan and spec disposition rules (IPD 21cow-zar75 / E-02)."""

    def _setup_repo(self, td: str) -> Path:
        root = Path(td)
        cfg = root / ".aw" / "config"
        cfg.mkdir(parents=True, exist_ok=True)
        (cfg / "project.json").write_text(
            json.dumps({"schema_version": 2, "metadata_schema": 2}),
            encoding="utf-8",
        )
        for p in (
            ".aw/records/backlog/open",
            ".aw/records/backlog/done",
            ".aw/records/plans/pending",
            ".aw/records/plans/executed",
            ".aw/records/plans/not-executed",
            ".aw/records/plans/superseded",
            ".aw/records/plans/reusable",
            ".aw/records/specs/approved",
            ".aw/records/specs/implemented",
            ".aw/records/specs/draft",
            ".aw/records/specs/to-review",
            ".aw/records/specs/reviewed",
            ".aw/records/specs/implementing",
            ".aw/records/specs/deferred",
            ".aw/records/specs/parked",
            ".aw/records/specs/superseded",
            ".agents/plans/executed",
            ".agents/docs/specs",
            ".aw/records/research",
            ".aw/records/reviews",
            ".aw/records/releases",
        ):
            (root / p).mkdir(parents=True, exist_ok=True)
        return root

    def test_plan_refusal_deferred_and_oq(self) -> None:
        """Refusal: pending, not-executed, superseded, reusable plans, and plans dir itself are refused."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_repo(td)
            # Create plans in various buckets
            p_drf = (
                root
                / ".aw/records/plans/pending/20261011-test01-01-pdrf01-draft.ipd.md"
            )
            p_drf.write_text(
                RecordBuilder().plan(id6="pdrf01", status="draft", text_only=True),
                encoding="utf-8",
            )

            p_rev = (
                root
                / ".aw/records/plans/pending/20261011-test01-01-prev01-toreview.ipd.md"
            )
            p_rev.write_text(
                RecordBuilder().plan(id6="prev01", status="to-review", text_only=True),
                encoding="utf-8",
            )

            p_not = (
                root
                / ".aw/records/plans/not-executed/20261011-test01-01-pnot01-notexecuted.ipd.md"
            )
            p_not.write_text(
                RecordBuilder().plan(
                    id6="pnot01", status="not-executed", text_only=True
                ),
                encoding="utf-8",
            )

            p_sup = (
                root
                / ".aw/records/plans/superseded/20261011-test01-01-psup01-superseded.ipd.md"
            )
            p_sup.write_text(
                RecordBuilder().plan(id6="psup01", status="superseded", text_only=True),
                encoding="utf-8",
            )

            p_reu = (
                root
                / ".aw/records/plans/reusable/20261011-test01-01-preu01-reusable.ipd.md"
            )
            p_reu.write_text(
                RecordBuilder().plan(id6="preu01", status="reusable", text_only=True),
                encoding="utf-8",
            )

            p_dir = root / ".aw/records/plans"

            unshipped_targets = [
                str(p_drf.relative_to(root)).replace("\\", "/"),
                str(p_rev.relative_to(root)).replace("\\", "/"),
                str(p_not.relative_to(root)).replace("\\", "/"),
                str(p_sup.relative_to(root)).replace("\\", "/"),
                str(p_reu.relative_to(root)).replace("\\", "/"),
                str(p_dir.relative_to(root)).replace("\\", "/"),
            ]

            for target in unshipped_targets:
                # 1. On a ## Deferred / out of scope bullet
                ob_def = ce.CarrierObligation(
                    "deferred", "p:Deferred[1]", 10, {"Carrier-Evidence": target}
                )
                v_def = ce.evaluate_carrier_obligation(root, ob_def)
                self.assertFalse(
                    v_def.legitimate, f"Expected {target} to be refused on deferred"
                )
                self.assertEqual(v_def.rule, "check.ipd-uncarried-obligation")
                self.assertIn(
                    "names a plan that has not shipped (is not in `executed/`)",
                    v_def.reason,
                )

                # 2. On an ### OQ-01 block
                ob_oq = ce.CarrierObligation(
                    "question", "OQ-01", 20, {"Carrier-Evidence": target}
                )
                v_oq = ce.evaluate_carrier_obligation(root, ob_oq)
                self.assertFalse(
                    v_oq.legitimate, f"Expected {target} to be refused on OQ"
                )
                self.assertEqual(v_oq.rule, "check.ipd-uncarried-obligation")
                self.assertIn(
                    "names a plan that has not shipped (is not in `executed/`)",
                    v_oq.reason,
                )

    def test_spec_refusal_without_carrier(self) -> None:
        """Refusal: non-implemented specs, README.md, and dir/status mismatches are refused."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_repo(td)
            statuses = (
                "draft",
                "to-review",
                "reviewed",
                "approved",
                "implementing",
                "deferred",
                "parked",
                "superseded",
            )
            for st in statuses:
                p = (
                    root
                    / f".aw/records/specs/{st}/20261011-spc{st[:3]}-01-spc{st[:3]}-test.spec.md"
                )
                p.write_text(
                    RecordBuilder().spec(
                        id6="sp1001",
                        status=st,
                        history=[f"- 2026-10-11 {st}: test"],
                        raw_fields={"Id": f"spc{st[:3]}"},
                        text_only=True,
                    ),
                    encoding="utf-8",
                )
                rel = str(p.relative_to(root)).replace("\\", "/")
                ob = ce.CarrierObligation(
                    "deferred", "p:Deferred[1]", 10, {"Carrier-Evidence": rel}
                )
                verdict = ce.evaluate_carrier_obligation(root, ob)
                self.assertFalse(
                    verdict.legitimate, f"Expected {st} spec to be refused"
                )
                self.assertEqual(verdict.rule, "check.ipd-uncarried-obligation")
                self.assertIn(
                    "names a spec that has not shipped (status is not `implemented`)",
                    verdict.reason,
                )

            # README.md
            readme = root / ".aw/records/specs/README.md"
            readme.write_text("# Specs README\n", encoding="utf-8")
            rel_rm = str(readme.relative_to(root)).replace("\\", "/")
            ob_rm = ce.CarrierObligation(
                "deferred", "p:Deferred[1]", 10, {"Carrier-Evidence": rel_rm}
            )
            v_rm = ce.evaluate_carrier_obligation(root, ob_rm)
            self.assertFalse(v_rm.legitimate)
            self.assertEqual(v_rm.rule, "check.ipd-uncarried-obligation")
            self.assertIn(
                "names a spec that has not shipped (status is not `implemented`)",
                v_rm.reason,
            )

            # Directory approved/ with - Status: implemented
            p_mis1 = (
                root
                / ".aw/records/specs/approved/20261011-spmis1-01-spmis1-test.spec.md"
            )
            p_mis1.write_text(
                RecordBuilder().spec(
                    id6="spmis1",
                    status="implemented",
                    history=["- 2026-10-11 implemented: ok"],
                    text_only=True,
                ),
                encoding="utf-8",
            )
            rel_mis1 = str(p_mis1.relative_to(root)).replace("\\", "/")
            ob_mis1 = ce.CarrierObligation(
                "deferred", "p:Deferred[1]", 10, {"Carrier-Evidence": rel_mis1}
            )
            v_mis1 = ce.evaluate_carrier_obligation(root, ob_mis1)
            self.assertFalse(v_mis1.legitimate)
            self.assertEqual(v_mis1.rule, "check.ipd-uncarried-obligation")
            self.assertIn(
                "names a spec that has not shipped (status is not `implemented`)",
                v_mis1.reason,
            )

            # Directory implemented/ with - Status: approved
            p_mis2 = (
                root
                / ".aw/records/specs/implemented/20261011-spmis2-01-spmis2-test.spec.md"
            )
            p_mis2.write_text(
                RecordBuilder().spec(
                    id6="spmis2",
                    status="approved",
                    history=["- 2026-10-11 approved: ok"],
                    text_only=True,
                ),
                encoding="utf-8",
            )
            rel_mis2 = str(p_mis2.relative_to(root)).replace("\\", "/")
            ob_mis2 = ce.CarrierObligation(
                "deferred", "p:Deferred[1]", 10, {"Carrier-Evidence": rel_mis2}
            )
            v_mis2 = ce.evaluate_carrier_obligation(root, ob_mis2)
            self.assertFalse(v_mis2.legitimate)
            self.assertEqual(v_mis2.rule, "check.ipd-uncarried-obligation")
            self.assertIn(
                "names a spec that has not shipped (status is not `implemented`)",
                v_mis2.reason,
            )

    @pytest.mark.core
    def test_fall_through_live_carrier_accepted(self) -> None:
        """Fall-through (F-08): unshipped Carrier-Evidence with valid - Carrier: returns HANDOFF (legitimate=True)."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_repo(td)
            car_path = (
                root / ".aw/records/plans/pending/20261011-test01-01-car001-live.ipd.md"
            )
            car_path.write_text(
                RecordBuilder().plan(
                    id6="car001",
                    status="to-review",
                    set="test01",
                    order=1,
                    text_only=True,
                ),
                encoding="utf-8",
            )
            pnd_path = (
                root / ".aw/records/plans/pending/20261011-test01-01-pnd001-test.ipd.md"
            )
            pnd_path.write_text(
                RecordBuilder().plan(
                    id6="pnd001",
                    status="to-review",
                    set="test01",
                    order=2,
                    text_only=True,
                ),
                encoding="utf-8",
            )
            spc_path = (
                root
                / ".aw/records/specs/approved/20261011-spc001-01-spc001-test.spec.md"
            )
            spc_path.write_text(
                RecordBuilder().spec(
                    id6="spc001",
                    status="approved",
                    history=["- 2026-10-11 approved: ok"],
                    text_only=True,
                ),
                encoding="utf-8",
            )

            rel_pnd = str(pnd_path.relative_to(root)).replace("\\", "/")
            rel_spc = str(spc_path.relative_to(root)).replace("\\", "/")

            carrier_index = ce._carrier_index(root)

            for ev in (rel_pnd, rel_spc):
                ob = ce.CarrierObligation(
                    "deferred",
                    "p:Deferred[1]",
                    10,
                    {"Carrier-Evidence": ev, "Carrier": "car001"},
                )
                verdict = ce.evaluate_carrier_obligation(
                    root, ob, carrier_index=carrier_index
                )
                self.assertTrue(verdict.legitimate)
                self.assertEqual(verdict.path, "HANDOFF")

    @pytest.mark.core
    def test_fall_through_unknown_carrier_refused(self) -> None:
        """Fall-through (F-08): unshipped Carrier-Evidence with unknown - Carrier: is refused."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_repo(td)
            pnd_path = (
                root / ".aw/records/plans/pending/20261011-test01-01-pnd001-test.ipd.md"
            )
            pnd_path.write_text(
                RecordBuilder().plan(
                    id6="pnd001",
                    status="to-review",
                    set="test01",
                    order=1,
                    text_only=True,
                ),
                encoding="utf-8",
            )
            spc_path = (
                root
                / ".aw/records/specs/approved/20261011-spc001-01-spc001-test.spec.md"
            )
            spc_path.write_text(
                RecordBuilder().spec(
                    id6="spc001",
                    status="approved",
                    history=["- 2026-10-11 approved: ok"],
                    text_only=True,
                ),
                encoding="utf-8",
            )

            rel_pnd = str(pnd_path.relative_to(root)).replace("\\", "/")
            rel_spc = str(spc_path.relative_to(root)).replace("\\", "/")

            carrier_index = ce._carrier_index(root)

            for ev in (rel_pnd, rel_spc):
                ob = ce.CarrierObligation(
                    "deferred",
                    "p:Deferred[1]",
                    10,
                    {"Carrier-Evidence": ev, "Carrier": "unk999"},
                )
                verdict = ce.evaluate_carrier_obligation(
                    root, ob, carrier_index=carrier_index
                )
                self.assertFalse(verdict.legitimate)
                self.assertEqual(verdict.rule, "check.ipd-uncarried-obligation")

    def test_acceptance_shipped_plans_and_specs_and_other_artifacts(self) -> None:
        """Acceptance: executed plans, implemented specs, and other records artifacts return SATISFIED."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_repo(td)
            # 1. Executed plan
            p_exc = (
                root
                / ".aw/records/plans/executed/20261011-test01-01-pexc01-test.ipd.md"
            )
            p_exc.write_text(
                RecordBuilder().plan(id6="pexc01", status="executed", text_only=True),
                encoding="utf-8",
            )
            # 2. Sharded executed plan
            (root / ".aw/records/plans/executed/202610").mkdir(
                parents=True, exist_ok=True
            )
            p_shd = (
                root
                / ".aw/records/plans/executed/202610/20261011-test01-01-pshd01-test.ipd.md"
            )
            p_shd.write_text(
                RecordBuilder().plan(id6="pshd01", status="executed", text_only=True),
                encoding="utf-8",
            )
            # 3. Legacy executed plan
            p_leg = (
                root / ".agents/plans/executed/20261011-test01-01-pleg01-test.ipd.md"
            )
            p_leg.write_text(
                RecordBuilder().plan(id6="pleg01", status="executed", text_only=True),
                encoding="utf-8",
            )
            # 4. Implemented spec
            s_imp = (
                root
                / ".aw/records/specs/implemented/20261011-simp01-01-simp01-test.spec.md"
            )
            s_imp.write_text(
                RecordBuilder().spec(
                    id6="simp01",
                    status="implemented",
                    history=["- 2026-10-11 implemented: ok"],
                    text_only=True,
                ),
                encoding="utf-8",
            )
            # 5. Sharded implemented spec
            (root / ".aw/records/specs/implemented/202610").mkdir(
                parents=True, exist_ok=True
            )
            s_shd = (
                root
                / ".aw/records/specs/implemented/202610/20261011-sshd01-01-sshd01-test.spec.md"
            )
            s_shd.write_text(
                RecordBuilder().spec(
                    id6="sshd01",
                    status="implemented",
                    history=["- 2026-10-11 implemented: ok"],
                    text_only=True,
                ),
                encoding="utf-8",
            )
            # 6. Legacy flat implemented spec
            s_leg = root / ".agents/docs/specs/20261011-sleg01-01-sleg01-test.spec.md"
            s_leg.write_text(
                RecordBuilder().spec(
                    id6="sleg01",
                    status="implemented",
                    history=["- 2026-10-11 implemented: ok"],
                    text_only=True,
                ),
                encoding="utf-8",
            )
            # 7. Backlog done
            b_don = (
                root
                / ".aw/records/backlog/done/20261011-bdon01-01-bdon01-test.backlog.md"
            )
            b_don.write_text(
                RecordBuilder().backlog(id6="bdon01", status="done", text_only=True),
                encoding="utf-8",
            )
            # 8. Backlog open
            b_opn = (
                root
                / ".aw/records/backlog/open/20261011-bopn01-01-bopn01-test.backlog.md"
            )
            b_opn.write_text(
                RecordBuilder().backlog(id6="bopn01", status="open", text_only=True),
                encoding="utf-8",
            )
            # 9. Research
            res = root / ".aw/records/research/20261011-res001-test.research.md"
            res.write_text("# Research\n", encoding="utf-8")
            # 10. Review
            rev = root / ".aw/records/reviews/20261011-rev001-test.review.md"
            rev.write_text("# Review\n", encoding="utf-8")
            # 11. Release
            rel = root / ".aw/records/releases/20261011-rel001-test.release.md"
            rel.write_text(
                RecordBuilder().release(id6="rel001", status="planned", text_only=True),
                encoding="utf-8",
            )

            accepted_artifacts = [
                p_exc,
                p_shd,
                p_leg,
                s_imp,
                s_shd,
                s_leg,
                b_don,
                b_opn,
                res,
                rev,
                rel,
            ]
            for art in accepted_artifacts:
                rel_path = str(art.relative_to(root)).replace("\\", "/")
                ob = ce.CarrierObligation(
                    "deferred", "p:Deferred[1]", 10, {"Carrier-Evidence": rel_path}
                )
                verdict = ce.evaluate_carrier_obligation(root, ob)
                self.assertTrue(
                    verdict.legitimate,
                    f"Expected {rel_path} to be accepted as SATISFIED",
                )
                self.assertEqual(
                    verdict.path,
                    "SATISFIED",
                    f"Expected {rel_path} path to be SATISFIED",
                )

    def test_descriptive_bound_plan_and_spec_136_char_path(self) -> None:
        """Bound: evaluate_durable_carrier and ipd_lint satisfy MAX_DESCRIPTIVE_LEN on 136-char path."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_repo(td)
            # Exactly 136-character relative paths
            # prefix (58) + pad (71) + suffix (7) = 136
            path_plan_136 = (
                ".aw/records/plans/pending/20261014-clusteredset-01-pln123-"
                + ("a" * 71)
                + ".ipd.md"
            )
            self.assertEqual(len(path_plan_136), 136)
            (root / path_plan_136).parent.mkdir(parents=True, exist_ok=True)
            (root / path_plan_136).write_text(
                RecordBuilder().plan(
                    title="Target", id6="pln123", status="to-review", text_only=True
                ),
                encoding="utf-8",
            )

            # prefix (59) + pad (69) + suffix (8) = 136
            path_spec_136 = (
                ".aw/records/specs/approved/20261014-clusteredset-01-spc123-"
                + ("b" * 69)
                + ".spec.md"
            )
            self.assertEqual(len(path_spec_136), 136)
            (root / path_spec_136).parent.mkdir(parents=True, exist_ok=True)
            (root / path_spec_136).write_text(
                RecordBuilder().spec(
                    title="Target",
                    id6="spc123",
                    status="approved",
                    history=["- 2026-10-14 approved: ok"],
                    text_only=True,
                ),
                encoding="utf-8",
            )

            # Test plan case
            plan_file = (
                root
                / ".aw/records/plans/pending/20261014-testset-01-plntst-test.ipd.md"
            )
            plan_text_plan = RecordBuilder().plan(
                title="Test Plan",
                when="2026-10-14",
                id6="plntst",
                set="testset",
                order=1,
                highest_e_allocated="01",
                readiness="go-pending-approval",
                open_questions=f"### OQ-01: Question\n\n- Carrier-Evidence: {path_plan_136}",
                body=f"## Detailed Implementation Checklist (TODO)\n\n- [ ] E-01 Item 1\n  - Execution state: performed\n\n## Validation and cross-check (verify before reporting done)\n\n- [ ] V-01 validates E-01\n  - Result: pass\n\n## Deferred / out of scope (with reason)\n\n- Row 1\n  - Carrier-Evidence: {path_plan_136}\n- Row 2\n  - Carrier-Evidence: {path_plan_136}\n- Row 3\n  - Carrier-Evidence: {path_plan_136}",
                raw_fields={"Status": "pending"},
                text_only=True,
            )
            plan_file.write_text(plan_text_plan, encoding="utf-8")

            drifts = ce.evaluate_durable_carrier(
                root, plan_path=plan_file, plan_text=plan_text_plan
            )
            self.assertEqual(len(drifts), 1)
            d = drifts[0]
            self.assertEqual(d.rule, "check.ipd-uncarried-obligation")
            self.assertTrue(attention_contract.is_safe_descriptive(d.detail))
            self.assertLessEqual(len(d.detail), attention_contract.MAX_DESCRIPTIVE_LEN)

            res = ipd_lint.lint_file(plan_file, checkpoint="pre-transition")
            uncarried = [
                diag
                for diag in res.diagnostics
                if diag.code == "check.ipd-uncarried-obligation"
            ]
            self.assertTrue(len(uncarried) >= 1)
            for diag in uncarried:
                self.assertTrue(attention_contract.is_safe_descriptive(diag.message))
                self.assertLessEqual(
                    len(diag.message), attention_contract.MAX_DESCRIPTIVE_LEN
                )

            # Test spec case
            spec_file = (
                root
                / ".aw/records/plans/pending/20261014-testset-02-spctst-test.ipd.md"
            )
            plan_text_spec = RecordBuilder().plan(
                title="Test Spec",
                when="2026-10-14",
                id6="spctst",
                set="testset",
                order=2,
                highest_e_allocated="01",
                readiness="go-pending-approval",
                open_questions=f"### OQ-01: Question\n\n- Carrier-Evidence: {path_spec_136}",
                body=f"## Detailed Implementation Checklist (TODO)\n\n- [ ] E-01 Item 1\n  - Execution state: performed\n\n## Validation and cross-check (verify before reporting done)\n\n- [ ] V-01 validates E-01\n  - Result: pass\n\n## Deferred / out of scope (with reason)\n\n- Row 1\n  - Carrier-Evidence: {path_spec_136}\n- Row 2\n  - Carrier-Evidence: {path_spec_136}\n- Row 3\n  - Carrier-Evidence: {path_spec_136}",
                raw_fields={"Status": "pending"},
                text_only=True,
            )
            spec_file.write_text(plan_text_spec, encoding="utf-8")

            drifts_s = ce.evaluate_durable_carrier(
                root, plan_path=spec_file, plan_text=plan_text_spec
            )
            self.assertEqual(len(drifts_s), 1)
            d_s = drifts_s[0]
            self.assertEqual(d_s.rule, "check.ipd-uncarried-obligation")
            self.assertTrue(attention_contract.is_safe_descriptive(d_s.detail))
            self.assertLessEqual(
                len(d_s.detail), attention_contract.MAX_DESCRIPTIVE_LEN
            )

            res_s = ipd_lint.lint_file(spec_file, checkpoint="pre-transition")
            uncarried_s = [
                diag
                for diag in res_s.diagnostics
                if diag.code == "check.ipd-uncarried-obligation"
            ]
            self.assertTrue(len(uncarried_s) >= 1)
            for diag in uncarried_s:
                self.assertTrue(attention_contract.is_safe_descriptive(diag.message))
                self.assertLessEqual(
                    len(diag.message), attention_contract.MAX_DESCRIPTIVE_LEN
                )

    @pytest.mark.core
    def test_grandfathering_executed_plan_ignored_by_check_durable_carrier(
        self,
    ) -> None:
        """Grandfathering: check_durable_carrier ignores an executed/ plan carrying unshipped Carrier-Evidence."""
        with tempfile.TemporaryDirectory() as td:
            root = self._setup_repo(td)
            p_pend = (
                root / ".aw/records/plans/pending/20261011-test01-01-ppnd01-test.ipd.md"
            )
            p_pend.write_text(
                RecordBuilder().plan(id6="ppnd01", status="to-review", text_only=True),
                encoding="utf-8",
            )
            s_app = (
                root
                / ".aw/records/specs/approved/20261011-sapp01-01-sapp01-test.spec.md"
            )
            s_app.write_text(
                RecordBuilder().spec(
                    id6="sapp01",
                    status="approved",
                    history=["- 2026-10-11 approved: ok"],
                    text_only=True,
                ),
                encoding="utf-8",
            )
            rel_p = str(p_pend.relative_to(root)).replace("\\", "/")
            rel_s = str(s_app.relative_to(root)).replace("\\", "/")

            p_old = (
                root / ".aw/records/plans/executed/20261001-test01-01-plnold-old.ipd.md"
            )
            p_old.write_text(
                RecordBuilder().plan(
                    title="Old Plan",
                    when="2026-10-01",
                    id6="plnold",
                    status="executed",
                    body=f"## Deferred / out of scope (with reason)\n\n- Row 1\n  - Carrier-Evidence: {rel_p}\n- Row 2\n  - Carrier-Evidence: {rel_s}",
                    text_only=True,
                ),
                encoding="utf-8",
            )

            drift = ce.check_durable_carrier(root)
            self.assertEqual([d for d in drift if "plnold" in d.path], [])


if __name__ == "__main__":
    unittest.main()

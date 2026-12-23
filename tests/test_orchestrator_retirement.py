"""orchretire Order 01 (`76tud-dat71`): the shared ON-DISK Set-completeness decision predicate.

WHAT THIS PINS, and why each half exists rather than merely that it does.

E-01/V-01, MEMBERSHIP FROM THE PLANS TREE. The defect being fixed is that
`oc_runipd._set_children_all_executed` reads `state["queue"]`, so a run that executes the Set's LAST
outstanding child sees ONE child rather than the Set. The CROSS-RUN case is therefore the load-bearing
test here: a Set whose children all sit in `executed/` and appear in NO queue must be readable in full.

E-02/V-02, THE TYPED DECISION. The old shape returned `(False, [])` for BOTH "children are unfinished"
and "there are no children", which is how `25fuk-xir76`'s durable event came to read "dependency-blocked
(unmet dependencies)" while naming no dependency. Every refusal cause is asserted to be DISTINCT and to
carry its own specifics. The `executed` test is an ALLOWLIST, so a status nobody has invented yet is
refused by construction; a denylist of known-bad values would silently admit it.

E-03/V-03, THE CHILD-TABLE PARSER, TESTED ON THE FOUR REAL COLUMN SHAPES. This is the half a synthetic
test suite would have got wrong. Measured across all five live orchestrators, the layouts share ONLY
the FIRST column and `rununify` has NO `Id` column at all:

    orchretire  | Order | Id | Child | Depends on |
    wslayout    | Order | Id | What it does | Set dependencies |
    runprofile  | Order | Id | Child | Responsibility | Depends on |
    lanectn     | Order | Id | Depth | Requirements owned | Prerequisite | What it delivers |
    rununify    | Order | What it does | Depends on |            <- NO `Id` COLUMN

So the fixtures below COPY those four real shapes instead of inventing a uniform one: a parser
validated only on this plan's own table format is validated on the one shape that was never going to
break. `rununify` also carries the non-numeric row tokens `03+` AND `last`, and `runprofile`
legitimately has SIX children on disk against five declared rows - the case that proves the
declared-vs-resolved comparison must stay ONE-DIRECTIONAL.

THE FAILURE DIRECTION IS ASSERTED, NOT ASSUMED. A false refusal leaves an orchestrator in `pending/`
(today's status quo); a false eligibility asserts a completion that never happened. Every ambiguous
input below is therefore expected to REFUSE.

MUCH OF THIS FILE IS TABLE-DRIVEN, because much of it was one shape repeated: build a Set on disk,
ask one question, assert one verdict. The tables group by SUBJECT (the decision, the child-table
parse, the membership read, the rollup's refusal gates, the live corpus) rather than by which plan
Order added the behavior, which is what the class boundaries used to track.

RETIREMENT IS A SAFETY GATE, SO NO ROW EVER ASSERTS MERELY "IT REFUSED". Every refusal row names the
EXACT typed reason and additionally pins the specifics that substantiate it (the `unfinished` map,
the `unauthored_rows` tuple, the detail naming what is being waited on), including asserting those
are EMPTY where the cause is something else. That is deliberate and it is the defect this Set fixed:
`25fuk-xir76`'s durable event read "dependency-blocked (unmet dependencies)" while naming no dependency,
because the old shape returned `(False, [])` for BOTH "children unfinished" and "no children". A
table asserting only a boolean would pass on that. Rows in the rollup-gate table further assert the
plan was left BYTE-UNCHANGED and IN PLACE, so a refusal that has already performed the transition is
not accepted as a refusal.

SOURCE-TEXT PINS WERE REPLACED WITH BEHAVIORAL TESTS, roughly two dozen of them, and this is the
largest change in the file. What they had in common: they asserted that some function's TEXT
contained or lacked a token (via `inspect.getsource`, an `ast.unparse` of one function body, or a
`read_text` of a whole module), which breaks on reformatting and on any rename, and which can be
satisfied by editing a COMMENT. Two bespoke helpers existed only to make such assertions survivable
and are now deleted with their last callers. Each was replaced by a test that DRIVES the code and
measures the observable result, or deleted where an existing behavioral test already covered it:

  * "the predicate performs no transition" now SNAPSHOTS the whole plans tree byte for byte, drives
    every decision path, and compares, so it catches a mutation by ANY spelling rather than by the
    seven tokens somebody thought to forbid;
  * "the rollup reuses the ONE canonical role message" now PATCHES `LIFECYCLE_ROLE_ERROR` to a
    sentinel and requires it in the refusal, which a hardcoded copy cannot produce;
  * "these gates are shared AS CODE" now patches each shared helper with a spy and drives BOTH
    transition paths, so a faithful copy of the helper's body fails where a name in a comment passed;
  * "the rollup does not reimplement the move or the commit" now NEUTRALIZES the shared transaction
    and asserts the plan did not move and HEAD did not advance;
  * "the gate and the dispatch cannot disagree" now asks BOTH sites about every Set shape and
    requires their verdicts to correspond, which a name-mentioning gate that then overrode the shared
    verdict would have passed;
  * "agy's branch short-circuits" now makes `execute_item` RAISE, so reaching it fails with the
    exception rather than with a claim about an `ast.If`;
  * "the ff-only merge is the only thing that advances the branch" now RECORDS every git command and
    the directory it ran in. This one found a real thing the pin could not see: a path-scoped
    `git checkout HEAD -- <the plan's own path>` that runs from `_release_own_uncommitted_plan_edit`,
    not from the function the pin inspected.

TESTS THAT ARE NOT ROWS CARRY A ONE-LINE DOCSTRING SAYING WHY. The recurring reasons: the subject is
the REAL repository rather than a fixture; the setup is materially different (a git-backed checkout,
a patched collaborator, a fault injection, a hand-built record); the claim is STRUCTURAL (a constant's
value, a symbol's existence, a record type's property); the assertion is an EXACT finding tuple where
a table row asserts membership; or the property is a before/after pair or a comparison of two results
to each other rather than to an expectation.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from agent_workflows import runner_shared as rs
from tests import support
from tests.support import REPO_ROOT
from tests.record_builder import RecordBuilder, assert_field

# ==================================================================================================
# Synthetic-repo helpers
# ==================================================================================================


def _plan_text(
    *,
    plan_id: str,
    set_id: str,
    order: int,
    status: str,
    kind: str | None = "child",
    body: str = "",
) -> str:
    from agent_workflows import plans as _plans

    raw_fields: dict[str, object] = {
        "Concern": "synthetic fixture.",
        "Scope": "synthetic fixture.",
    }
    if status in _plans.RECOGNIZED:
        eff_status = status
    else:
        eff_status = "approved"
        raw_fields["Status"] = status
    if kind is None:
        eff_kind = "child"
        raw_fields["Kind"] = None
    else:
        eff_kind = kind
    return str(
        RecordBuilder().plan(
            title="synthetic",
            when="2026-09-06",
            plan_role=eff_kind,
            scope_paths="grandfathered",
            status=eff_status,
            set=set_id,
            order=order,
            id6=plan_id,
            body=body,
            raw_fields=raw_fields,
            text_only=True,
        )
    )


def _ensure_schema_2(repo: Path) -> None:
    cfg = repo / ".aw" / "config" / "project.json"
    if not cfg.is_file():
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text('{"metadata_schema": 2}\n', encoding="utf-8")


def _clear_existing_plan_id(repo: Path, plan_id: str) -> None:
    meta = repo / ".aw" / "records" / "meta" / f"{plan_id}.jsonl"
    if meta.is_file():
        meta.unlink()
    plans_root = repo / ".aw" / "records" / "plans"
    if plans_root.is_dir():
        for existing in plans_root.rglob(f"*-{plan_id}-*.ipd.md"):
            existing.unlink()


def _write_plan(
    repo: Path,
    bucket: str,
    *,
    plan_id: str,
    set_id: str,
    order: int,
    status: str,
    kind: str | None = "child",
    body: str = "",
) -> Path:
    from agent_workflows import plans as _plans

    _ensure_schema_2(repo)
    _clear_existing_plan_id(repo, plan_id)
    raw_fields: dict[str, object] = {
        "Concern": "synthetic fixture.",
        "Scope": "synthetic fixture.",
    }
    if status in _plans.RECOGNIZED:
        eff_status = status
    else:
        eff_status = "approved"
        raw_fields["Status"] = status
    if kind is None:
        eff_kind = "child"
        raw_fields["Kind"] = None
    else:
        eff_kind = kind
    path = RecordBuilder(repo).plan(
        title="synthetic",
        slug="synthetic",
        when="2026-09-06",
        plan_role=eff_kind,
        scope_paths="grandfathered",
        status=eff_status,
        disposition=bucket,
        set=set_id,
        order=order,
        id6=plan_id,
        body=body,
        raw_fields=raw_fields,
    )
    assert isinstance(path, Path)
    return path


def _table(header_cells: list[str], rows: list[list[str]]) -> str:
    """Render a child-IPDs section with an EXPLICIT column layout.

    The layout is a PARAMETER precisely because the five real orchestrators disagree about it; a
    helper that hardcoded one would defeat the purpose of these fixtures.
    """

    out = [f"## {rs._CHILD_IPDS_HEADING}", ""]
    out.append("| " + " | ".join(header_cells) + " |")
    out.append("|" + "|".join(["---"] * len(header_cells)) + "|")
    for row in rows:
        out.append("| " + " | ".join(row) + " |")
    out.append("")
    return "\n".join(out)


class _Repo:
    """A throwaway repo containing only a plans tree."""

    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def close(self) -> None:
        self._tmp.cleanup()


class SyntheticSetCase(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = _Repo()
        self.addCleanup(self.repo.close)

    @property
    def root(self) -> Path:
        return self.repo.root

    def make_set(
        self,
        setid: str,
        children: list[tuple[str, int, str, str]],
        *,
        header: list[str] | None = None,
        declared_rows: list[str] | None = None,
        orchestrator_status: str = "approved",
        orchestrator_id: str = "orc000",
        orchestrator_body: str | None = None,
        with_orchestrator: bool = True,
    ) -> None:
        """`children` is a list of `(id6, order, status, bucket)`."""

        for id6, order, status, bucket in children:
            _write_plan(
                self.root,
                bucket,
                plan_id=id6,
                set_id=setid,
                order=order,
                status=status,
            )
        if not with_orchestrator:
            return
        if orchestrator_body is None:
            cells = header or ["Order", "Id", "Child", "Depends on"]
            tokens = declared_rows or [
                f"{order:02d}" for _id6, order, _s, _b in children
            ]
            rows = [[tok] + ["x"] * (len(cells) - 1) for tok in tokens]
            orchestrator_body = _table(cells, rows)
        _write_plan(
            self.root,
            "pending",
            plan_id=orchestrator_id,
            set_id=setid,
            order=0,
            status=orchestrator_status,
            kind="orchestrator",
            body=orchestrator_body,
        )


# ==================================================================================================
# V-01: membership is read from the PLANS TREE, across runs
# ==================================================================================================


class MembershipReadsThePlansTree(SyntheticSetCase):
    """Membership is read from the PLANS TREE on disk, ACROSS runs, and never from a queue.

    ONE table replaces five tests (the cross-run case, the pending/executed split, the kind-not-
    counting case, the ordering case, and the empty/unknown selector case). Each wrote a synthetic
    Set, called `read_set_membership`, and asserted some part of the returned membership.

    THE WHOLE MEMBERSHIP IS ASSERTED PER ROW, which is what the table bought. The old tests each
    checked ONE facet: the cross-run test checked the child ids and statuses, the split test checked
    only the (id, status) pairs, the kind test checked only the counts, and the ordering test checked
    only the orders. So a resolver that returned the right children in the right order while
    misidentifying WHICH member is the orchestrator passed four of the five. Every row now pins the
    orchestrator's id6, the child list IN ORDER, the statuses, and the member/child counts together.

    THE BUCKET IS A COLUMN, AND IT IS THE DEFECT THIS PREDICATE EXISTS TO FIX.
    `oc_runipd._set_children_all_executed` read `state["queue"]`, so a run that executed a Set's LAST
    outstanding child saw ONE child rather than the Set. The cross-run row is therefore load-bearing:
    its children sit in `executed/` and appear in NO queue (the row asserts the repo has no run state
    at all), and it must still be read in full. A queue-scoped check cannot answer it.

    THE EMPTY AND UNKNOWN SELECTORS ARE ROWS, NOT RAISES, deliberately: an unresolvable Set must
    return an EMPTY membership rather than throw, because the caller's next step is a refusal decision
    and an exception there would abort a whole run over one mistyped setid.
    """

    #: (case, children as (id6, order, status, bucket), the selector to resolve, the expected
    #:  orchestrator id6 or None, the expected child ids IN ORDER, the expected member COUNT, why)
    MEMBERSHIPS = (
        (
            "every child in `executed/`, with NO run state anywhere",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "executed", "executed"),
                ("ccc333", 3, "executed", "executed"),
            ],
            None,
            "orc000",
            ["aaa111", "bbb222", "ccc333"],
            4,
            "THE CROSS-RUN CASE, which is the whole reason this predicate reads DISK. None of these "
            "children is in any queue and the repo has no run state at all, yet the Set must be seen "
            "as complete. The queue-scoped predicate it replaces saw ONE child here, so a run that "
            "executed the last outstanding child could never retire the parent",
        ),
        (
            "members SPLIT across `pending/` and `executed/`",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "approved", "pending"),
            ],
            None,
            "orc000",
            ["aaa111", "bbb222"],
            3,
            "the tree is read across BUCKETS, so a partially finished Set is seen whole. Reading one "
            "bucket would make a Set look complete by ignoring the children that are not done yet, "
            "which is the direction that retires a parent early",
        ),
        (
            "one child, so the orchestrator cannot be identified by COUNTING",
            [("aaa111", 1, "executed", "executed")],
            None,
            "orc000",
            ["aaa111"],
            2,
            "the orchestrator is distinguished by KIND (and by Order 0), not by being the first or "
            "the only member. With a single child, a resolver that guessed would have a 50% chance of "
            "reporting the child as the parent and the parent as a child, at which point the parent's "
            "own status would gate retirement on itself",
        ),
        (
            "children written OUT of order",
            [
                ("ccc333", 3, "executed", "executed"),
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "executed", "executed"),
            ],
            None,
            "orc000",
            ["aaa111", "bbb222", "ccc333"],
            4,
            "children come back sorted by ORDER regardless of the sequence they were written in, "
            "which is what lets a caller name the first unfinished child meaningfully rather than "
            "naming whichever file the filesystem happened to list first",
        ),
        (
            "an EMPTY selector",
            [("aaa111", 1, "executed", "executed")],
            "",
            None,
            [],
            0,
            "AN UNRESOLVABLE SELECTOR RETURNS AN EMPTY MEMBERSHIP RATHER THAN RAISING. The caller's "
            "next step is a refusal decision, and an exception here would abort a whole run over one "
            "bad selector instead of refusing one item",
        ),
        (
            "a WHITESPACE selector",
            [("aaa111", 1, "executed", "executed")],
            "   ",
            None,
            [],
            0,
            "whitespace is not a setid, and it is what an empty CLI argument most often becomes",
        ),
        (
            "an UNKNOWN selector",
            [("aaa111", 1, "executed", "executed")],
            "nosuchset",
            None,
            [],
            0,
            "a mistyped setid resolves to nothing rather than to the Set that happens to exist, which "
            "is what keeps a typo from retiring a real orchestrator",
        ),
        (
            "an id6-SHAPED Set name that collides with nothing",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "executed", "executed"),
            ],
            "zzz999",
            "orc000",
            ["aaa111", "bbb222"],
            3,
            "`selectors.resolve` ranks `id6` ABOVE `setid`, and this repo HAS 6-char Set names "
            "(`awhelp`, `clianx`, `detrun`, `agyrun`, `59qex-pef48`, `ocsync`, `awuiux`, `rstodo`, "
            "measured), so an unpinned resolve could match a PLAN whose `Id` equals the setid and "
            "return ONE file where the Set has six. This row pins that a 6-char Set name still "
            "resolves normally when nothing collides",
        ),
    )

    def test_every_selector_yields_its_exact_membership(self):
        wrong = []
        for (
            case,
            children,
            selector,
            orchestrator,
            child_ids,
            members,
            why,
        ) in self.MEMBERSHIPS:
            repo = _Repo()
            self.addCleanup(repo.close)
            setid = "zzz999" if selector == "zzz999" else "probe"
            for id6, order, status, bucket in children:
                _write_plan(
                    repo.root,
                    bucket,
                    plan_id=id6,
                    set_id=setid,
                    order=order,
                    status=status,
                )
            _write_plan(
                repo.root,
                "pending",
                plan_id="orc000",
                set_id=setid,
                order=0,
                status="approved",
                kind="orchestrator",
                body=_table(
                    ["Order", "Id", "Child", "Depends on"],
                    [[f"{o:02d}", "x", "x", "x"] for _i, o, _s, _b in children],
                ),
            )
            m = rs.read_set_membership(
                repo.root, setid if selector is None else selector
            )
            problems = []
            got_orchestrator = (
                m.orchestrator.id6 if m.orchestrator is not None else None
            )
            if got_orchestrator != orchestrator:
                problems.append(
                    f"the orchestrator is {got_orchestrator!r}, expected {orchestrator!r}"
                )
            if m.orchestrator is not None:
                if not m.orchestrator.is_orchestrator:
                    problems.append(
                        "the member returned as the orchestrator does not report "
                        "`is_orchestrator`, so the two ways of asking disagree"
                    )
                if m.orchestrator.kind != "orchestrator":
                    problems.append(
                        f"its kind is {m.orchestrator.kind!r}, not 'orchestrator'"
                    )
            if [c.id6 for c in m.children] != child_ids:
                problems.append(
                    f"children are {[c.id6 for c in m.children]!r} IN THIS ORDER, expected "
                    f"{child_ids!r}"
                )
            if [c.order for c in m.children] != sorted(c.order for c in m.children):
                problems.append(
                    f"children are not sorted by Order: {[c.order for c in m.children]!r}"
                )
            if len(m.members) != members:
                problems.append(
                    f"the member count is {len(m.members)}, expected {members} (children plus the "
                    "orchestrator)"
                )
            expected_statuses = {
                status for id6, _o, status, _b in children if id6 in child_ids
            }
            got_statuses = {c.status for c in m.children}
            if child_ids and got_statuses != expected_statuses:
                problems.append(
                    f"child statuses are {got_statuses!r}, expected {expected_statuses!r}"
                )
            if (repo.root / ".aw" / "records" / "runs").exists():
                problems.append(
                    "fixture sanity: this repo must contain NO run state, or the cross-run claim is "
                    "not being measured"
                )
            if problems:
                wrong.append(
                    f"  {case} (selector {selector!r}):\n"
                    + "".join(f"    - {p}\n" for p in problems)
                    + f"    this row exists because: {why}"
                )
        self.assertEqual(
            wrong,
            [],
            f"membership was wrong for {len(wrong)} of {len(self.MEMBERSHIPS)} selectors. ONE tree "
            "walk answers all of them, so read the grouping. If the RESOLVED rows fail while the "
            "empty/unknown rows pass, the walk is finding fewer members than exist, and the severe "
            "version of that is a Set looking COMPLETE because the unfinished children were not seen "
            "at all: this is the queue-scoped defect the predicate was written to replace. If the "
            "ORCHESTRATOR cell is wrong on the single-child row, identification fell back to "
            "counting or to position. If the empty/unknown rows RAISE instead of returning nothing, "
            "one mistyped setid will abort a whole run rather than refusing one item. FIX: the member "
            f"count is children PLUS the orchestrator, so it is one more than the child list.\n"
            + "\n".join(wrong),
        )

    def test_membership_resolution_edge_cases_and_repo_corpus(self):
        # Legacy order zero plan with no kind bullet
        member = rs.SetMember(
            id6="old001", order=0, kind="", status="executed", path=Path("x")
        )
        self.assertTrue(member.is_orchestrator)
        child = rs.SetMember(
            id6="old002", order=2, kind="", status="executed", path=Path("x")
        )
        self.assertFalse(child.is_orchestrator)

        # Colliding setid and plan id6
        _write_plan(
            self.root,
            "executed",
            plan_id="zzz999",
            set_id="other",
            order=1,
            status="executed",
        )
        self.make_set(
            "zzz999",
            [("aaa111", 1, "executed", "executed")],
        )
        m = rs.read_set_membership(self.root, "zzz999")
        self.assertEqual(m.children, ())
        self.assertIn("not as a Set name", m.resolution_note)
        d = rs.evaluate_set_retirement(self.root, "zzz999")
        self.assertFalse(d.eligible)
        self.assertEqual(d.reason, rs.RETIRE_REFUSED_NO_ORCHESTRATOR)
        self.assertIn("not as a Set name", d.detail)

        # Real repository setids
        from agent_workflows import artifact_meta as _am

        with _am.scan_once():
            for setid in (
                "awhelp",
                "clianx",
                "rstodo",
                "agyrun",
                "awreleases",
                "ocsync",
                "awuiux",
                "detrun",
            ):
                m_repo = rs.read_set_membership(REPO_ROOT, setid)
                self.assertEqual(m_repo.resolution_note, "")
                self.assertTrue(m_repo.members, f"{setid} resolved to nothing")


# ==================================================================================================
# V-02: one TYPED reason per refusal cause, and an allowlist rather than a denylist
# ==================================================================================================


class TypedRefusalReasons(SyntheticSetCase):
    """RETIREMENT IS A SAFETY GATE, so EVERY refusal cause keeps its OWN ROW and its OWN reason.

    ONE table replaces sixteen tests across four classes (`TypedRefusalReasons`,
    `ExecutedIsAnAllowlist`, `RealColumnShapeFixtures`, `ParserFailsClosed`). Every one built a
    synthetic Set on disk, called `evaluate_set_retirement`, and asserted the eligibility plus one
    typed reason; they differed only in the Set.

    THE REASON IS NEVER "IT REFUSED". That is the whole point of this table and the reason it is
    stricter than the tests it replaces rather than looser. Each row names the EXACT
    `RETIRE_REFUSED_*` reason, and the failure message says which one it got instead, because the
    defect this predicate was written to fix (`25fuk-xir76`) was precisely a refusal that could not say
    WHY: the old shape returned `(False, [])` for both "children are unfinished" and "there are no
    children", so a durable event read "dependency-blocked (unmet dependencies)" while naming no
    dependency at all. A table that asserted only `eligible is False` would pass on that defect, so
    every row additionally asserts the `unfinished` map and the `unauthored_rows` tuple, including
    asserting they are EMPTY where the cause is something else. A reason that starts firing for the
    wrong cause therefore fails on TWO cells, not one.

    ALL FIVE OUTCOMES ARE REPRESENTED, and the runner's four documented refusals each have at least
    one row of their own: `unfinished-children`, `no-children`, `unauthored-child-rows`,
    `no-orchestrator`, plus `eligible`. The fifth refusal the runner performs, a REFUSING TRANSITION,
    is not reachable from this predicate at all (it decides, it does not transition) and is pinned
    separately by `TheFourRefusalReasonsAreDistinguishable`, which drives the dispatcher.

    THE POSITIVE ROWS ARE IN THE SAME TABLE AND THEY CARRY UNUSUAL WEIGHT HERE. A predicate that
    refused everything would satisfy every refusal row while making retirement impossible; but the
    dangerous direction is the opposite one, so the eligible rows are also where a FALSE ELIGIBILITY
    would show up. Their failure message says which way the gate broke, because a false refusal
    merely leaves an orchestrator in `pending/` (today's status quo) while a false eligibility
    asserts a completion that never happened.

    THE COLUMN LAYOUT IS A COLUMN, copied from the five real orchestrators rather than invented. The
    layouts share ONLY the first column and `rununify` has NO `Id` column at all, so a parser
    validated on this plan's own table format is validated on the one shape that was never going to
    break. Keeping the shapes as rows in the same table as the status cases is what shows that a
    parse failure and an unfinished child are DIFFERENT refusals rather than one generic one.

    `executed` IS AN ALLOWLIST, which is why the non-executed statuses are rows rather than a
    denylist assertion: a status nobody has invented yet is refused BY CONSTRUCTION. A denylist would
    silently admit any status added to the vocabulary later, which is how a conservative gate stops
    gating without anyone editing it.
    """

    #: Column layouts COPIED from the five live orchestrators (measured), because they disagree:
    #:     orchretire  | Order | Id | Child | Depends on |
    #:     wslayout    | Order | Id | What it does | Set dependencies |
    #:     runprofile  | Order | Id | Child | Responsibility | Depends on |
    #:     lanectn     | Order | Id | Depth | Requirements owned | Prerequisite | What it delivers |
    #:     rununify    | Order | What it does | Depends on |            <- NO `Id` COLUMN
    ORCHRETIRE_HEADER = ["Order", "Id", "Child", "Depends on"]
    WSLAYOUT_HEADER = ["Order", "Id", "What it does", "Set dependencies"]
    RUNPROFILE_HEADER = ["Order", "Id", "Child", "Responsibility", "Depends on"]
    LANECTN_HEADER = [
        "Order",
        "Id",
        "Depth",
        "Requirements owned",
        "Prerequisite",
        "What it delivers",
    ]
    RUNUNIFY_HEADER = ["Order", "What it does", "Depends on"]

    #: The statuses that are NOT `executed`. Includes casing variants, near-misses, and a status
    #: nobody has invented, which is what makes this an ALLOWLIST test rather than a denylist one.
    #: Statuses that are NOT terminal, so a child carrying one must REFUSE its Set's retirement.
    #:
    #: `superseded` AND `not-executed` WERE REMOVED FROM THIS LIST 2026-09-24 (backlog `69sig-vom95`), and
    #: that is the fix rather than a weakening of the test. They are TERMINAL dispositions: a plan in
    #: either state was deliberately retired and will never run, so requiring it to reach `executed`
    #: wedged its Set forever. Measured: `hostdedup` had four terminal children (`22xur-dow57` superseded on
    #: 2026-09-23) and `78cor-rem47` was still refused, naming a child whose printed remedy ("run the missing
    #: children") could never be followed. `AGENTS.md` simultaneously REQUIRES such a plan to be retired
    #: as `superseded`, so the gate refused a state the lifecycle mandates. They are asserted POSITIVELY
    #: by `test_a_deliberately_retired_child_does_not_wedge_its_set` below.
    #:
    #: THE ALLOWLIST PROPERTY IS UNCHANGED, which is what this test exists to defend. The accepted set
    #: is still an allowlist, now derived from `ipd_schema.TERMINAL`, so a status invented later is
    #: still refused until someone deliberately admits it there. The casing variants and the near-miss
    #: remain, because "exact token" must keep meaning exact.
    NON_EXECUTED = (
        "substantially-complete",
        "approved",
        "reviewed",
        "to-review",
        "draft",
        "blocked",
        "dependency-blocked",
        "merge-needs-human",
        "merge-refused",
        "partial",
        "executing",
        "Executed",
        "EXECUTED",
        "executed-ish",
        "some-status-nobody-has-invented-yet",
    )

    #: (case, children as (id6, order, status, bucket), the header layout, the declared row tokens
    #:  (None = derive from the children), an explicit orchestrator BODY (None = build the table),
    #:  whether to write an orchestrator at all, expected eligibility, the EXACT expected reason,
    #:  the expected `unfinished` map, the expected `unauthored_rows`, a detail substring, why)
    #:
    #: THE REASONS ARE `rs.RETIRE_*` CONSTANTS HERE, deliberately, and this is the opposite choice
    #: from the literal `IPD-*` codes in `test_ipd_lint.py`. These strings are NOT a published
    #: interface: they are consumed inside this repository by the dispatcher and written into run
    #: records, and `TypedRefusalReasons.test_the_five_outcomes_are_all_distinct` below pins that the
    #: constants are five DISTINCT values. What must never happen is two causes COLLAPSING onto one
    #: reason, and referencing the constants catches that while a renaming (which breaks nothing
    #: outside the repo) does not need to fail here.
    DECISIONS = (
        (
            "every child executed, this plan's own column layout",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "executed", "executed"),
            ],
            ORCHRETIRE_HEADER,
            None,
            None,
            True,
            True,
            rs.RETIRE_ELIGIBLE,
            {},
            (),
            None,
            "THE POSITIVE ROW, and the one the whole mechanism exists to reach. Every refusal row "
            "below is vacuous while this is broken, because a predicate that refused everything "
            "would satisfy all of them and make retirement impossible",
        ),
        (
            "every child executed, the `wslayout` five-row layout",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "executed", "executed"),
                ("ccc333", 3, "executed", "executed"),
                ("ddd444", 4, "executed", "executed"),
                ("eee555", 5, "executed", "executed"),
            ],
            WSLAYOUT_HEADER,
            None,
            None,
            True,
            True,
            rs.RETIRE_ELIGIBLE,
            {},
            (),
            None,
            "a SECOND positive row on a DIFFERENT real layout, so eligibility is not an accident of "
            "one column arrangement. `wslayout` is the shape where all five declared rows resolve",
        ),
        (
            "every child executed, the `lanectn` six-column layout with a `Depth` column",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "executed", "executed"),
            ],
            LANECTN_HEADER,
            None,
            None,
            True,
            True,
            rs.RETIRE_ELIGIBLE,
            {},
            (),
            None,
            "the widest real layout. An extra column between `Id` and the description must not shift "
            "what the parser reads as the Order token",
        ),
        (
            "SIX children on disk against FIVE declared rows (`runprofile`)",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "executed", "executed"),
                ("ccc333", 3, "executed", "executed"),
                ("ddd444", 4, "executed", "executed"),
                ("eee555", 5, "executed", "executed"),
                ("fff666", 6, "executed", "executed"),
            ],
            RUNPROFILE_HEADER,
            ["01", "02", "03", "04", "05"],
            None,
            True,
            True,
            rs.RETIRE_ELIGIBLE,
            {},
            (),
            None,
            "F-7: THE COMPARISON IS ONE-DIRECTIONAL. A symmetric 'table and disk must match' rule "
            "would refuse a legitimately EXTENDED Set forever, and `runprofile` really is in this "
            "shape. An UNDECLARED child is not the unauthored-rows rule's business; its STATUS is "
            "the executed rule's business, which the row below pins",
        ),
        (
            "an UNDECLARED extra child that is NOT executed",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "executed", "executed"),
                ("fff666", 6, "reviewed", "pending"),
            ],
            RUNPROFILE_HEADER,
            ["01", "02"],
            None,
            True,
            False,
            rs.RETIRE_REFUSED_UNFINISHED_CHILDREN,
            {"fff666": "reviewed"},
            (),
            None,
            "the companion to the row above, and together they are the whole rule: an extra child "
            "does not refuse for being UNDECLARED, but it is still gated on being EXECUTED. Without "
            "this pair, 'one-directional' could be implemented as 'ignore undeclared children "
            "entirely', which would retire a parent over an unfinished child",
        ),
        (
            "one child approved and one reviewed",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "approved", "pending"),
                ("ccc333", 3, "reviewed", "pending"),
            ],
            ORCHRETIRE_HEADER,
            None,
            None,
            True,
            False,
            rs.RETIRE_REFUSED_UNFINISHED_CHILDREN,
            {"bbb222": "approved", "ccc333": "reviewed"},
            (),
            None,
            "REFUSAL REASON 1 OF 4, and R-9: a refusal that cannot NAME what it is waiting for is "
            "the `25fuk-xir76` defect. The `unfinished` map must carry the id AND the actual status of "
            "every waiting child, and the EXECUTED child must NOT appear in it",
        ),
        (
            "a child with NO `- Status:` bullet at all",
            [("aaa111", 1, "", "pending")],
            ORCHRETIRE_HEADER,
            ["01"],
            None,
            True,
            False,
            rs.RETIRE_REFUSED_UNFINISHED_CHILDREN,
            {"aaa111": "<no Status:>"},
            (),
            None,
            "AN ABSENT STATUS IS NOT DONE. Read as complete it would be the worst possible default, "
            "because a malformed plan file would retire its parent; the allowlist makes absence "
            "refuse by construction. MEASURED WHILE WRITING THIS TABLE: the missing status is "
            "reported as the SENTINEL `<no Status:>` rather than as an empty string, which is the "
            "better behavior and is pinned here rather than loosened, because a refusal reading "
            '"bbb222 ()" would not tell a human the bullet is absent as opposed to blank',
        ),
        (
            "a Set with NO children",
            [],
            ORCHRETIRE_HEADER,
            [],
            None,
            True,
            False,
            rs.RETIRE_REFUSED_NO_CHILDREN,
            {},
            (),
            "no child plans",
            "REFUSAL REASON 2 OF 4, AND THE MEASURED DEFECT ITSELF. This is the case that produced "
            "`(False, [])` and a durable event naming no dependency at all. It must be its OWN "
            "reason, distinct from unfinished-children, and its `unfinished` map must be EMPTY: an "
            "empty list dressed up as an unmet dependency is exactly what `25fuk-xir76` recorded",
        ),
        (
            "a Set with children but NO Order-0 orchestrator",
            [("aaa111", 1, "executed", "executed")],
            ORCHRETIRE_HEADER,
            None,
            None,
            False,
            False,
            rs.RETIRE_REFUSED_NO_ORCHESTRATOR,
            {},
            (),
            "no Order-0 orchestrator",
            "REFUSAL REASON 3 OF 4: there is nothing to retire. Distinct from no-children because "
            "the remedy is opposite (author a parent, versus author children), and a caller that "
            "confused them would tell a human to do the wrong thing",
        ),
        (
            "a declared row resolving to NO plan on disk",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "executed", "executed"),
            ],
            ORCHRETIRE_HEADER,
            ["01", "02", "03"],
            None,
            True,
            False,
            rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS,
            {},
            ("03",),
            None,
            "REFUSAL REASON 4 OF 4, and THE 2.5 CASE: every child that EXISTS is executed, so a "
            "naive rule would retire the parent. The declared row `03` was never authored, so the "
            "work it names has not been done and the token must be carried verbatim for a human to "
            "act on",
        ),
        (
            "the `rununify` Id-less layout with the real tokens `03+` and `last`",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "executed", "executed"),
            ],
            RUNUNIFY_HEADER,
            ["01", "02", "03+", "last"],
            None,
            True,
            False,
            rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS,
            {},
            ("03+", "last"),
            None,
            "THE REAL `25fuk-xir76` SHAPE: three columns, NO `Id` column, and two non-numeric tokens that "
            "stood unauthored by deliberate design for two weeks. A parser keyed on a named `Id` "
            "header crashes or vacuously PASSES here, and a vacuous pass retires the parent",
        ),
        (
            "a Child IPDs section containing PROSE and no table",
            [("aaa111", 1, "executed", "executed")],
            ORCHRETIRE_HEADER,
            None,
            f"## {rs._CHILD_IPDS_HEADING}\n\nThe child breakdown is DELIBERATELY NOT FIXED HERE.\n",
            True,
            False,
            rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS,
            {},
            (),
            "no rows could be parsed",
            "THE PARSER FAILS CLOSED. An unparseable section is never read as 'fully authored', and "
            "the detail says the rows could not be PARSED rather than that a row was unauthored, so "
            "a human is sent to the table rather than to a missing child",
        ),
        (
            "NO Child IPDs section at all",
            [("aaa111", 1, "executed", "executed")],
            ORCHRETIRE_HEADER,
            None,
            "## Goal\n\nx\n",
            True,
            False,
            rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS,
            {},
            (),
            "no rows could be parsed",
            "a missing section is the same fail-closed outcome as an unparseable one: absence of a "
            "declaration is not a declaration that there is nothing to declare",
        ),
    )

    def test_every_cause_yields_its_OWN_typed_reason_with_its_OWN_specifics(self):
        wrong = []
        for (
            case,
            children,
            header,
            declared,
            body,
            with_orchestrator,
            eligible,
            reason,
            unfinished,
            unauthored,
            detail_substring,
            why,
        ) in self.DECISIONS:
            # A fresh repo per row: `make_set` writes into `self.root`, so rows must not share one.
            repo = _Repo()
            self.addCleanup(repo.close)
            setid = "probe"
            for id6, order, status, bucket in children:
                _write_plan(
                    repo.root,
                    bucket,
                    plan_id=id6,
                    set_id=setid,
                    order=order,
                    status=status,
                )
            if with_orchestrator:
                orchestrator_body = body
                if orchestrator_body is None:
                    tokens = (
                        declared
                        if declared is not None
                        else [f"{order:02d}" for _i, order, _s, _b in children]
                    )
                    orchestrator_body = _table(
                        header, [[t] + ["x"] * (len(header) - 1) for t in tokens]
                    )
                _write_plan(
                    repo.root,
                    "pending",
                    plan_id="orc000",
                    set_id=setid,
                    order=0,
                    status="approved",
                    kind="orchestrator",
                    body=orchestrator_body,
                )
            d = rs.evaluate_set_retirement(repo.root, setid)
            problems = []
            if d.eligible is not eligible:
                problems.append(
                    f"eligible is {d.eligible!r}, expected {eligible!r}"
                    + (
                        "  <-- A FALSE ELIGIBILITY ASSERTS A COMPLETION THAT NEVER HAPPENED"
                        if d.eligible
                        else ""
                    )
                )
            if d.reason != reason:
                problems.append(
                    f"reason is {d.reason!r}, expected {reason!r}; a refusal that reports the WRONG "
                    "cause sends a human to fix the wrong thing"
                )
            if dict(d.unfinished) != unfinished:
                problems.append(
                    f"unfinished is {dict(d.unfinished)!r}, expected {unfinished!r}"
                )
            if tuple(d.unauthored_rows) != unauthored:
                problems.append(
                    f"unauthored_rows is {tuple(d.unauthored_rows)!r}, expected {unauthored!r}"
                )
            if not d.detail.strip():
                problems.append(
                    "the detail is EMPTY, so a caller would have to invent the sentence it writes "
                    "into the durable record"
                )
            elif detail_substring is not None and detail_substring not in d.detail:
                problems.append(
                    f"the detail must contain {detail_substring!r}; it said {d.detail!r}"
                )
            # Every unfinished child must be NAMED in the detail with its status, and no FINISHED
            # child may be, which is the `25fuk-xir76` requirement stated positively and negatively.
            for child, status in unfinished.items():
                if child not in d.detail:
                    problems.append(
                        f"the detail does not name the waiting child {child!r}: {d.detail!r}"
                    )
                elif status and status not in d.detail:
                    problems.append(
                        f"the detail names {child!r} but not its status {status!r}: {d.detail!r}"
                    )
            # ONLY ON A REFUSAL. An ELIGIBLE detail legitimately ENUMERATES the executed children
            # ("all N child(ren) are executed (aaa111, bbb222)"), which is the evidence for the
            # verdict rather than a misdescription; measured while writing this table.
            if not eligible:
                for id6, _order, status, _bucket in children:
                    if status == "executed" and id6 in d.detail:
                        problems.append(
                            f"the detail names {id6!r}, which IS executed, so the refusal "
                            f"misdescribes what it is waiting for: {d.detail!r}"
                        )
            for token in unauthored:
                if token not in d.detail:
                    problems.append(
                        f"the detail does not carry the unauthored token {token!r} verbatim, so a "
                        f"human cannot find the row to author: {d.detail!r}"
                    )
            if problems:
                wrong.append(
                    f"  {case}:\n"
                    + "".join(f"    - {p}\n" for p in problems)
                    + f"    this row exists because: {why}"
                )
        self.assertEqual(
            wrong,
            [],
            f"the retirement decision was wrong for {len(wrong)} of {len(self.DECISIONS)} Sets. THIS "
            "IS A SAFETY GATE, so the DIRECTION of the failure decides how bad it is and the two are "
            "not comparable. A row that should REFUSE and is now ELIGIBLE asserts a completion that "
            "never happened: the runner will retire an orchestrator whose work is unfinished or whose "
            "child table declares rows nobody authored, and the plan lands in `executed/` claiming "
            "work no agent performed. A row that should be ELIGIBLE and now refuses merely leaves the "
            "parent in `pending/`, which is the pre-fix status quo and costs a human one command. "
            "READ THE REASON CELLS NEXT: if two DIFFERENT causes now report the SAME reason, the "
            "predicate has collapsed them, which is precisely the `25fuk-xir76` defect where a "
            "no-children Set produced `(False, [])` and a run summary claimed an unmet dependency it "
            "could not name. If the reasons are right but the `unfinished`/`unauthored_rows` cells or "
            "the detail are wrong, the gate still gates but its record cannot substantiate the "
            "refusal, so a human is told to wait without being told for what. FIX: the eligible rows "
            f"differ only in COLUMN LAYOUT, all copied from live orchestrators; if only those fail "
            f"together the child-table PARSER broke, not the status rule.\n"
            + "\n".join(wrong),
        )

    def test_only_the_exact_token_executed_qualifies(self):
        """The ALLOWLIST, swept over every status that is NOT `executed`.

        Kept as its own test rather than seventeen rows in the table above, for a reason that is the
        point of the test: it iterates a LIST OF STATUSES against ONE fixed Set shape, so the
        assertion is that the token comparison is EXACT rather than that a particular Set refuses.
        Folding these into `DECISIONS` would add seventeen near-identical rows whose eligible/reason/
        unfinished cells are all the same, which would bury the thirteen rows that each encode a
        different rule.

        ASSERTED AS AN ALLOWLIST rather than as a denylist of known-bad values, because a denylist
        silently admits any status added to the vocabulary later, which is how a conservative gate
        stops gating without anyone editing it. The casing variants (`Executed`, `EXECUTED`) and the
        near-miss (`executed-ish`) are what make "exact token" mean exact, and
        `some-status-nobody-has-invented-yet` is the row that stands in for the future.

        `substantially-complete` IS IN THIS LIST AND IS HONESTLY LABELLED: it means finalize REFUSED
        (`49niq-guv71`), so it is not done. It is a RUN-STATE disposition rather than a plan-file
        `- Status:`, so this predicate will not meet it from its own input; the guard defends against
        the value arriving from ANOTHER caller, and this test proves the guard, NOT that real plan
        data contains the value.
        """

    def test_allowlist_and_outcome_distinctness_invariants(self):
        outcomes = {
            rs.RETIRE_ELIGIBLE,
            rs.RETIRE_REFUSED_UNFINISHED_CHILDREN,
            rs.RETIRE_REFUSED_NO_CHILDREN,
            rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS,
            rs.RETIRE_REFUSED_NO_ORCHESTRATOR,
        }
        self.assertEqual(len(outcomes), 5)

        self.make_set("d1", [("aaa111", 1, "executed", "executed")])
        self.make_set("d2", [("bbb222", 1, "approved", "pending")])
        self.make_set("d3", [], declared_rows=[])
        for setid in ("d1", "d2", "d3", "nosuch"):
            self.assertTrue(rs.evaluate_set_retirement(self.root, setid).detail)

        m = rs.read_set_membership(REPO_ROOT, "lanectn")
        by_id = {c.id6: c.status for c in m.children}
        self.assertIn(by_id.get("43qeb-fip42"), {"approved", "executed"})
        self.assertNotIn("substantially-complete", set(by_id.values()))

        # Swept allowlist over non-executed statuses
        wrong = []
        for status in self.NON_EXECUTED:
            repo = _Repo()
            self.addCleanup(repo.close)
            _write_plan(
                repo.root,
                "pending",
                plan_id="aaa111",
                set_id="allow",
                order=1,
                status=status,
            )
            _write_plan(
                repo.root,
                "pending",
                plan_id="orc000",
                set_id="allow",
                order=0,
                status="approved",
                kind="orchestrator",
                body=_table(self.ORCHRETIRE_HEADER, [["01", "x", "x", "x"]]),
            )
            d = rs.evaluate_set_retirement(repo.root, "allow")
            problems = []
            if d.eligible:
                problems.append(
                    "QUALIFIED AS EXECUTED, so this status would retire an orchestrator"
                )
            if d.reason != rs.RETIRE_REFUSED_UNFINISHED_CHILDREN:
                problems.append(
                    f"reason is {d.reason!r}, expected {rs.RETIRE_REFUSED_UNFINISHED_CHILDREN!r}"
                )
            if dict(d.unfinished) != {"aaa111": status}:
                problems.append(
                    f"unfinished is {dict(d.unfinished)!r}, expected {{'aaa111': {status!r}}}"
                )
            if status not in d.detail:
                problems.append(f"the detail does not name the status: {d.detail!r}")
            if problems:
                wrong.append(
                    f"  status {status!r}:\n"
                    + "".join(f"    - {p}\n" for p in problems)
                )
        self.assertEqual(wrong, [])

    def test_a_deliberately_retired_child_does_not_wedge_its_set(self):
        """A `superseded` or `not-executed` child ENDS its participation; the Set may retire.

        THE MEASURED BUG (backlog `69sig-vom95`, 2026-09-24). The unfinished-children test compared each
        child against the single value `SET_RETIREMENT_DONE_STATUS` (`executed`), so ONE deliberately
        retired child refused its orchestrator FOREVER. Set `hostdedup` had four children, all four
        terminal (`54zay-qid96`, `52juv-has64`, `75dus-puc97` executed; `22xur-dow57` superseded on 2026-09-23 because
        `14kiy-fip96` had overtaken its work), and `78cor-rem47` was still reported `dependency-blocked` naming
        `22xur-dow57 (superseded)`. The remedy the runner printed, "run the missing children", was
        UNFOLLOWABLE: a superseded plan must never run.

        IT WAS THE LIFECYCLE CONTRADICTING ITSELF. `AGENTS.md` REQUIRES a plan that will never run to be
        retired as `superseded`/`not-executed` rather than filed `executed` (which "would falsely claim
        implementation"), so the documented lifecycle mandated a state this gate could not accept, and
        every Set holding a correctly retired child was unretirable.

        ASSERTED IN BOTH DIRECTIONS, because the fix must not become a hole: the Set RETIRES when the
        remaining child is terminal, and it still REFUSES when that child is merely `approved`. The
        companion sweep above proves the allowlist still rejects every NON-terminal status.

        AND THE DETAIL MUST NOT LIE, which is the half a looser fix would miss: retiring a Set whose
        child was retired must NOT report "all N children are executed". The message names each child's
        real disposition, so a human reading it can tell a landed Set from one that closed over
        deliberately abandoned work.
        """

        for retired_status in ("superseded", "not-executed"):
            with self.subTest(retired=retired_status):
                repo = _Repo()
                self.addCleanup(repo.close)
                _write_plan(
                    repo.root,
                    "executed",
                    plan_id="aaa111",
                    set_id="retired",
                    order=1,
                    status="executed",
                )
                _write_plan(
                    repo.root,
                    retired_status,
                    plan_id="bbb222",
                    set_id="retired",
                    order=2,
                    status=retired_status,
                )
                _write_plan(
                    repo.root,
                    "pending",
                    plan_id="orc000",
                    set_id="retired",
                    order=0,
                    status="approved",
                    kind="orchestrator",
                    body=_table(
                        self.ORCHRETIRE_HEADER,
                        [["01", "x", "x", "x"], ["02", "x", "x", "x"]],
                    ),
                )

                d = rs.evaluate_set_retirement(repo.root, "retired")
                self.assertTrue(
                    d.eligible,
                    f"a {retired_status!r} child WEDGED its Set: reason={d.reason!r} "
                    f"unfinished={dict(d.unfinished)!r} detail={d.detail!r}. That child can never "
                    "run, so requiring it to reach 'executed' makes the Set unretirable forever, "
                    "which is the bug 69sig-vom95 records.",
                )
                self.assertEqual(d.reason, rs.RETIRE_ELIGIBLE)
                self.assertEqual(dict(d.unfinished), {})

                # THE DETAIL MUST NOT CLAIM THE RETIRED CHILD EXECUTED.
                self.assertIn(
                    retired_status,
                    d.detail,
                    "the eligible detail must NAME the retired child's real disposition, or a human "
                    f"cannot tell this Set closed over abandoned work: {d.detail!r}",
                )
                self.assertIn("bbb222", d.detail)
                self.assertNotIn(
                    f"all 2 child(ren) are {rs.SET_RETIREMENT_DONE_STATUS} ",
                    d.detail,
                    "the detail asserts every child executed, which is FALSE when one was "
                    f"{retired_status!r}: {d.detail!r}",
                )

        # THE FIX IS NOT A HOLE: a NON-terminal child still refuses.
        repo = _Repo()
        self.addCleanup(repo.close)
        _write_plan(
            repo.root,
            "executed",
            plan_id="aaa111",
            set_id="mixed",
            order=1,
            status="executed",
        )
        _write_plan(
            repo.root,
            "pending",
            plan_id="bbb222",
            set_id="mixed",
            order=2,
            status="approved",
        )
        _write_plan(
            repo.root,
            "pending",
            plan_id="orc000",
            set_id="mixed",
            order=0,
            status="approved",
            kind="orchestrator",
            body=_table(
                self.ORCHRETIRE_HEADER, [["01", "x", "x", "x"], ["02", "x", "x", "x"]]
            ),
        )
        d = rs.evaluate_set_retirement(repo.root, "mixed")
        self.assertFalse(
            d.eligible,
            "an 'approved' child is NOT terminal and must still refuse retirement; admitting it "
            f"would retire a Set over work that never ran: {d.detail!r}",
        )
        self.assertEqual(d.reason, rs.RETIRE_REFUSED_UNFINISHED_CHILDREN)
        self.assertEqual(dict(d.unfinished), {"bbb222": "approved"})


class ChildTableParserTests(SyntheticSetCase):
    """What the child-table parser reads as a declared row, and what it must SKIP.

    ONE table replaces five tests (`RealColumnShapeFixtures.test_the_rununify_table_parses_without_an_id_column`,
    `ParserFailsClosed`'s header/alignment, right-aligned-separator, decorated-token and
    other-section cases). Each built an orchestrator body and asserted the token tuple that
    `parse_declared_child_orders` returned, or that it refused.

    SEPARATE FROM `TypedRefusalReasons` ON PURPOSE, because the subject is different: that table
    asserts the DECISION over a whole Set, and this asserts the PARSE, i.e. the exact tuple of tokens
    read out of one document. The distinction matters because a parse that silently returns NOTHING
    is the vacuous-pass risk: `parsed=False` must be the fail-closed signal, and a table of
    eligibility verdicts cannot tell "parsed nothing" apart from "parsed correctly and found nothing
    wrong".

    EVERY ROW ASSERTS THE EXACT TOKEN TUPLE, which is stronger than the tests it replaces. Three of
    them asserted only `assertTrue(parsed)` plus an eligibility verdict, so a parser that read the
    ALIGNMENT row as a child, or read a table from a DIFFERENT section, could still produce an
    eligible Set and pass. Naming the tuple is what makes the skip rules assertable.
    """

    #: (case, the orchestrator body, the expected token tuple, whether the parse must SUCCEED, why)
    PARSES = (
        (
            "this plan's own four-column layout",
            _table(
                ["Order", "Id", "Child", "Depends on"],
                [["01", "`aaa111`", "x", "none"]],
            ),
            ("01",),
            True,
            "the base case. The `Id` cell holds a BACKTICKED id6, as every real orchestrator writes "
            "it, so the parser is reading the Order column and not stumbling on the decoration",
        ),
        (
            "the `rununify` three-column layout with NO `Id` column",
            _table(["Order", "What it does", "Depends on"], [["01", "x", "none"]]),
            ("01",),
            True,
            "THE SHAPE THAT WAS NEVER GOING TO WORK BY ACCIDENT. A parser keyed on a named `Id` "
            "header crashes here or returns nothing, and returning nothing is a VACUOUS PASS "
            "upstream: the Set would look fully authored and the parent would be retired",
        ),
        (
            "a RIGHT-ALIGNED separator row (`|---:|`)",
            "\n".join(
                [
                    f"## {rs._CHILD_IPDS_HEADING}",
                    "",
                    "| Order | Id | What it does | Set dependencies |",
                    "|---:|---|---|---|",
                    "| 01 | `aaa111` | x | none |",
                    "",
                ]
            ),
            ("01",),
            True,
            "`wslayout` and `runprofile` both write alignment rows in this form. The separator must "
            "be SKIPPED rather than read as a declared child: read as one, `---:` becomes an "
            "unauthored row and the parent is refused forever for a formatting choice",
        ),
        (
            "DECORATED order tokens (backticked and bolded)",
            "\n".join(
                [
                    f"## {rs._CHILD_IPDS_HEADING}",
                    "",
                    "| Order | What it does | Depends on |",
                    "|---|---|---|",
                    "| `01` | x | none |",
                    "| **02** | x | 01 |",
                    "",
                ]
            ),
            ("01", "02"),
            True,
            "`rununify` writes `| 01 | **AUTHORED ...** |`, so real tables carry markdown emphasis on "
            "the Order cell. The token must be read THROUGH the decoration, and note the expected "
            "tuple is the BARE tokens: a parser that returned '`01`' with backticks would then fail "
            "to match the child on disk and report it unauthored",
        ),
        (
            "a table in ANOTHER section, before the Child IPDs section",
            "\n".join(
                [
                    "## Findings",
                    "",
                    "| # | Sev | Where |",
                    "|---|---|---|",
                    "| 99 | HIGH | somewhere |",
                    "",
                    f"## {rs._CHILD_IPDS_HEADING}",
                    "",
                    "| Order | Id | Child | Depends on |",
                    "|---|---|---|---|",
                    "| 01 | `aaa111` | x | none |",
                    "",
                ]
            ),
            ("01",),
            True,
            "THE SECTION FENCE, and the exact-tuple assertion is what pins it. A Findings table's "
            "first column holds a FINDING NUMBER (`99` here), so a parser that read the whole "
            "document would declare a child at Order 99 that no plan can ever satisfy, and the Set "
            "would be refused permanently for a row nobody wrote",
        ),
        (
            "a Child IPDs section holding PROSE and no table",
            f"## {rs._CHILD_IPDS_HEADING}\n\nThe child breakdown is DELIBERATELY NOT FIXED HERE.\n",
            (),
            False,
            "FAIL CLOSED: `parsed` must be FALSE, not an empty success. The distinction is the whole "
            "reason this test asserts the flag separately, because an empty tuple with `parsed=True` "
            "reads as 'a fully authored table declaring no children', which retires the parent",
        ),
        (
            "no Child IPDs section at all",
            "## Goal\n\nx\n",
            (),
            False,
            "the same fail-closed signal for a missing section, so absence and unparseability are "
            "not distinguished into one working and one broken path",
        ),
    )

    def test_every_table_shape_parses_to_its_exact_declared_tokens(self):
        wrong = []
        for case, body, tokens, parsed_ok, why in self.PARSES:
            repo = _Repo()
            self.addCleanup(repo.close)
            _write_plan(
                repo.root,
                "executed",
                plan_id="aaa111",
                set_id="parse",
                order=1,
                status="executed",
            )
            orch = _write_plan(
                repo.root,
                "pending",
                plan_id="orc000",
                set_id="parse",
                order=0,
                status="approved",
                kind="orchestrator",
                body=body,
            )
            got_tokens, got_parsed = rs.parse_declared_child_orders(
                orch.read_text(encoding="utf-8")
            )
            problems = []
            if bool(got_parsed) is not parsed_ok:
                problems.append(
                    f"parsed is {got_parsed!r}, expected {parsed_ok!r}"
                    + (
                        "  <-- an empty-but-SUCCESSFUL parse reads as a fully authored table "
                        "declaring no children, which retires the parent"
                        if got_parsed
                        else ""
                    )
                )
            if tuple(got_tokens) != tokens:
                problems.append(
                    f"tokens are {tuple(got_tokens)!r}, expected {tokens!r}"
                )
            if problems:
                wrong.append(
                    f"  {case}:\n"
                    + "".join(f"    - {p}\n" for p in problems)
                    + f"    this row exists because: {why}"
                )
        self.assertEqual(
            wrong,
            [],
            f"the child-table parser was wrong for {len(wrong)} of {len(self.PARSES)} table shapes.\n"
            + "\n".join(wrong),
        )

        for token in ("03+", "last", "many", "3-5", "??", "TBD", "0x02", "1.5"):
            with self.subTest(token=token):
                repo = _Repo()
                self.addCleanup(repo.close)
                _write_plan(
                    repo.root,
                    "executed",
                    plan_id="aaa111",
                    set_id="tok",
                    order=1,
                    status="executed",
                )
                _write_plan(
                    repo.root,
                    "pending",
                    plan_id="orc000",
                    set_id="tok",
                    order=0,
                    status="approved",
                    kind="orchestrator",
                    body=_table(
                        ["Order", "Id", "Child", "Depends on"],
                        [["01", "x", "x", "x"], [token, "x", "x", "x"]],
                    ),
                )
                d = rs.evaluate_set_retirement(repo.root, "tok")
                self.assertFalse(d.eligible, f"token {token!r} must refuse")
                self.assertEqual(d.reason, rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS)
                self.assertIn(token, d.unauthored_rows)


# `RealColumnShapeFixtures` AND `ParserFailsClosed` WERE REMOVED HERE, their twelve tests absorbed
# by `TypedRefusalReasons.DECISIONS` (the verdict per column layout and per refusal cause) and
# `ChildTableParserTests.PARSES` (the exact declared tokens per table shape).
#
# WHY THE MERGE IS NOT A LOSS, stated because deleting parser coverage deserves scrutiny. Every case
# those classes held is a row now, and most rows are STRICTER than the test they replace: the four
# real column layouts were previously asserted only through an eligibility verdict (so a parser that
# read the ALIGNMENT row, or a table from ANOTHER section, could still produce `eligible=True` and
# pass), and they now pin the EXACT token tuple plus the `parsed` flag. The one-directional
# declared-vs-disk comparison keeps BOTH of its cases, adjacent, since the pair is the rule. The
# token sweep (`03+`, `last`, `many`, `3-5`, `??`, `TBD`, `0x02`, `1.5`) survives as its own test in
# `ChildTableParserTests`, because it iterates TOKENS against one layout where the table iterates
# LAYOUTS.


class RealRepositorySets(unittest.TestCase):
    """The predicate against THIS repository's real Sets: the measurements the plan is built on.

    ONE table replaces seven tests, each of which called `evaluate_set_retirement` on one live Set and
    asserted its verdict, several of them also re-parsing the orchestrator's table for non-vacuity.

    WHY A CORPUS TABLE EARNS ITS KEEP HERE. The synthetic tables above prove the RULES; these rows
    prove the rules meet the real column layouts, the real child counts and the real statuses. A
    parser validated only on fixtures is validated on shapes this file's author imagined, and the four
    live layouts disagree in ways nobody would invent (`rununify` has no `Id` column at all).

    EVERY ROW ASSERTS NON-VACUITY, which the old split did unevenly. Three of the seven re-parsed the
    child table to prove the refusal was about child STATUS rather than a table the reader failed to
    parse; four did not, so a parser regression could turn an eligible Set into an
    unauthored-rows refusal and pass. Now `parsed` is asserted on every row, alongside the child count
    and the status set, so a row can say WHY it reached its verdict and not merely that it did.

    THESE ROWS ARE WRITTEN AGAINST MEASURED STATE AND MUST BE RE-MEASURED, NOT LOOSENED. Each carries
    its own re-measurement history, because these Sets legitimately advance: a child reaching
    `executed` flips a refusal to eligible, and a NEW child being authored flips it back (measured on
    `lanectn`, four times). When a row goes red, re-measure and re-point it at a Set that still has
    the property, rather than weakening the assertion.

    URGENCY, preserved because it is the strongest argument this class contains: the runner gates lane
    integration on a bare whole-repo `pytest`, so one red test here refuses integration for EVERY lane
    that finishes afterwards. On 2026-09-14 that stranded eight plans in one night. Do not leave a red
    row here.
    """

    #: (setid, expected eligibility, the EXACT expected reason, the expected `unfinished` map, the
    #:  expected `unauthored_rows`, the minimum child count, the expected set of child statuses,
    #:  why this row exists and what to do when it goes red)
    LIVE_SETS = (
        (
            "wslayout",
            True,
            rs.RETIRE_ELIGIBLE,
            {},
            (),
            5,
            {"executed"},
            "THE STABLE ELIGIBLE CARRIER: every child genuinely executed, four-column layout. This "
            "row is what proves the refusal rows below are not vacuous, since a predicate that "
            "refused every real Set would satisfy all of them",
        ),
        (
            "lanectn",
            True,
            rs.RETIRE_ELIGIBLE,
            {},
            (),
            7,
            {"executed"},
            "THE MOST RE-MEASURED SET IN THE REPOSITORY, six columns including a `Depth` column. "
            "History: originally refused on two approved children; 2026-09-08 `43qeb-fip42` recovered; "
            "2026-09-14 `92vuf-rav62` integrated, so ELIGIBLE; 2026-09-16 a SEVENTH child (`21ren-wif52`) was "
            "AUTHORED, so REFUSED again (a new child appearing, not a child completing); 2026-09-17 "
            "`21ren-wif52` reached executed, so ELIGIBLE. WHY THAT CHILD EXISTS is the lesson: parent "
            "`10rub-kiy41` carried an E-02 no child covered, and retirement SKIPS the pre-transition E/V "
            "checkpoint by design, so with six children executed that item would have been marked "
            "complete having never been performed. The child count is asserted at >= 7 so the Set "
            "cannot become eligible by LOSING that child",
        ),
        (
            "rununify",
            True,
            rs.RETIRE_ELIGIBLE,
            {},
            (),
            12,
            {"executed"},
            "THE THREE-COLUMN, NO-`Id` LAYOUT, and the Set that motivated the unauthored-rows rule. "
            "Its placeholder rows `03+` and `last` stood unauthored by deliberate design and the "
            "runner correctly refused the parent on every run for two weeks; on the maintainer's "
            "2026-09-14 ruling they were replaced with nine named children, all now executed. "
            "RE-MEASURED 2026-09-22 AND RE-POINTED PER THIS CLASS'S OWN RULE (re-measure, never "
            "loosen): the row asserted ELIGIBLE with 11 children, and a TWELFTH child `89zez-zig66` was "
            "authored on 2026-09-22, so the parent is correctly refused again. That is "
            "this class's documented 'a NEW child being AUTHORED flips eligible back to refused' "
            "case, arriving for the same reason as `10rub-kiy41` above: the orchestrator coverage gate "
            "found this parent carrying E-02 and E-03 that no child covered, and retirement SKIPS "
            "the pre-transition E/V checkpoint, so those two items would have been marked complete "
            "having never been performed. The Set therefore now exercises BOTH halves of the "
            "eligible/refused transition over its history rather than only the eligible end. "
            "RE-POINTED A SECOND TIME 2026-09-22 (`89zez-zig66` `to-review` -> `reviewed`), and this "
            "second move is worth distinguishing from the first because it is a DIFFERENT event "
            "class than the two this row's prose already names. The first re-point recorded a child "
            "APPEARING; this one records a child ADVANCING WITHOUT COMPLETING, when `/plan-review` "
            "set `89zez-zig66` to `reviewed`. The predicate is unaffected and that is the POINT: "
            "`SET_RETIREMENT_DONE_STATUS` is an allowlist of exactly `executed`, so every "
            "non-executed status is equally unfinished and the refusal REASON does not move. Only "
            "the observed status strings move, which is why re-pointing them is a re-measurement "
            "and not a loosening. A THIRD move is expected and is not a defect: when `89zez-zig66` "
            "reaches `approved` this row reads `approved`, and when it reaches `executed` the Set "
            "flips back to ELIGIBLE with all twelve children executed. Re-measure then; do not "
            "widen the status set to admit several values at once, which would stop this row "
            "detecting anything. "
            "BOTH PREDICTED MOVES THEN HAPPENED, 2026-09-23, and this row is re-pointed at the "
            "SECOND of them: `89zez-zig66` was promoted to `approved` (the third move, which needed no "
            "edit because the unfinished map is keyed by id6 and only its VALUE changed) and then "
            "EXECUTED, so the Set is ELIGIBLE with all twelve children `executed` and the "
            "unfinished map is empty. The row therefore now asserts the ELIGIBLE end, and its "
            "history above is the record of it reaching there: eligible at 11 children, refused "
            "when a 12th was authored, refused through that child's `to-review` -> `reviewed` -> "
            "`approved` advance, eligible again on its execution. That is every transition this "
            "class describes, exercised on one real Set. "
            "WHY THE TWELFTH CHILD MATTERED, restated because this row is now GREEN and a green "
            "row invites deletion: the coverage gate found `25fuk-xir76` carrying an E-02 and E-03 no "
            "child covered, and retirement SKIPS the pre-transition E/V checkpoint, so both would "
            "have ticked unperformed. `89zez-zig66` performed them (the characterization baseline in "
            "`tests/test_rununify_characterization.py`, the residue disposition in research "
            "`10vuh-zay45`, and the Set's verdict) and only THEN let this row go eligible. "
            "WHEN THIS GOES RED, expect it to be because a THIRTEENTH child was authored, and "
            "re-point it rather than deleting it: `orchretire` and `wslayout` above already carry "
            "the stable-eligible property, so this row's value is its refusal HISTORY plus the "
            "twelve-child count, which is asserted at >= 12 so the Set cannot become eligible by "
            "LOSING a child",
        ),
        (
            "runprofile",
            True,
            rs.RETIRE_ELIGIBLE,
            {},
            (),
            6,
            {"executed"},
            "THE ONE-DIRECTIONAL COMPARISON, measured on the real Set that has it: the child table "
            "declares Orders 01-05 while SIX children exist on disk, and the extra child must NOT "
            "produce an unauthored-rows refusal. A symmetric 'table and disk must match' rule would "
            "refuse this legitimately extended Set forever",
        ),
        (
            "orchretire",
            True,
            rs.RETIRE_ELIGIBLE,
            {},
            (),
            3,
            {"executed"},
            "THIS SET'S OWN orchestrator, whose layout the fixtures copy as their baseline. Included "
            "so the table covers the shape a reader of this file is most likely to assume is the only "
            "one",
        ),
        (
            "orchprobe",
            False,
            rs.RETIRE_REFUSED_UNFINISHED_CHILDREN,
            {"53heq-pic48": "approved"},
            (),
            3,
            {"executed", "approved"},
            "THE UNFINISHED-CHILDREN REFUSAL, pinned against a Set that HAS one today. The carrier "
            "must have a FULLY AUTHORED child table, so a refusal here can ONLY be the "
            "unfinished-children rule and never the unauthored-rows rule that `runstop` pins, which "
            "keeps the two reasons independently tested. WHEN THIS GOES RED, re-point it at another "
            "Set with a real unfinished child rather than deleting it. "
            "RE-POINTED 2026-09-23 FROM `commitguard` TO `orchprobe`, and the whole history below is "
            "kept because it is the evidence that this row tracks a moving corpus correctly rather "
            "than being nursed. `commitguard`'s LAST unfinished child `14giv-fug82` reached `executed` "
            "when its lane was integrated, so that Set became `eligible` with child statuses "
            "`{'executed'}` and could no longer carry an unfinished-children refusal AT ALL - a "
            "terminal exit from this property, not another within-lifecycle advance like the three "
            "re-measurements below. Re-pointed rather than loosened, exactly as this row's own "
            "guidance instructs. `orchprobe` was chosen by MEASURING every live Set (twelve are "
            "refused for unfinished children today) and taking the one whose profile matches what "
            "`commitguard` had: fully authored table, three children, statuses "
            "`{'executed','approved'}`, and a single `approved` holdout (`53heq-pic48`), so the row keeps "
            "its exact shape and its discriminating power. The named successor `runnoop` (`49bah-vox50`) "
            "was NOT used: it does not currently carry this refusal, so pinning it would have "
            "asserted a state the repository does not have. NOTE `53heq-pic48` HAS THREE ABANDONED LANES "
            "holding re-validation records, so when it lands this row goes red again; the next "
            "carrier should be picked by re-running the same measurement rather than guessed. "
            "THE HISTORY OF THE PREVIOUS CARRIER, `commitguard`, FOLLOWS. "
            "RE-MEASURED 2026-09-20: a THIRD child (`14giv-fug82`, `to-review`) was AUTHORED, so the "
            "unfinished map and the status set both grew and the child count went 2 -> 3. This is a "
            "child APPEARING, not a child completing, which is exactly the `lanectn` history above "
            "(a seventh child authored 2026-09-16 flipped that Set from eligible back to refused). "
            "WHY THAT CHILD EXISTS is the same lesson too: parent `23rec-dem11` carried an E-03 (a "
            "cross-child honesty comparison of Order 01's shipped gate disclosures against Order "
            "02's shipped contract sentences) that NO child covered, and retirement SKIPS the "
            "pre-transition E/V checkpoint by design, so the ORCHESTRATOR COVERAGE GATE refused a "
            "run rather than let that item be marked complete unperformed. The parent's own OQ-02 "
            "had already named 'add an Order 03 child' as the fix. The refusal REASON is unchanged, "
            "which is the property this row actually pins. "
            "RE-MEASURED 2026-09-21: `14giv-fug82` advanced `to-review` -> `reviewed` (a `/plan-review` "
            "ran on it), so its entry in the unfinished map and the status set moved with it. The "
            "child COUNT is still 3 and the refusal reason is STILL "
            "`RETIRE_REFUSED_UNFINISHED_CHILDREN`, so this is the ordinary within-lifecycle advance "
            "this row's own guidance predicts, not a change of property. Re-pointed rather than "
            "loosened: `reviewed` is asserted exactly, so a child reaching `approved` or `executed` "
            "will correctly turn this row red again. RE-MEASURED 2026-09-22 AND IT DID EXACTLY "
            "THAT, which is this row working as designed rather than breaking: `52qoz-biz65` reached "
            "`executed`, so it LEFT the unfinished map and the status set lost `approved`. The "
            "child COUNT is still 3 and the refusal REASON is STILL "
            "`RETIRE_REFUSED_UNFINISHED_CHILDREN` (carried by `14giv-fug82` alone now), so the property "
            "this row pins is intact and only the membership moved. NOTE THE DIRECTION IS THE "
            "OPPOSITE of the two prior re-measurements: those were children APPEARING, this is a "
            "child COMPLETING, so this row has now exercised both directions of the transition. "
            "`52qoz-biz65` was finalized by hand after run `run-20260922T003657Z-1022108` was "
            "signal-stopped leaving its verified lane unintegrated; the work landed in `13192e38` "
            "and the record closed in `5d8779e8`",
        ),
        (
            "runstop",
            False,
            rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS,
            {},
            ("00", "-"),
            6,
            {"executed"},
            "THE 2.5 CASE ON REAL DATA: every child IS executed, so a naive rule would retire this "
            "orchestrator, and only the unauthored rows `00` and `-` stop it. This is the row that "
            "proves the unauthored-rows rule is reachable on real layouts and not just on fixtures. "
            "WHEN THIS GOES RED, `selfcommit` (row `02`) is the obvious successor",
        ),
    )


# ==================================================================================================
# Scope fence: this child DECIDES ONLY
# ==================================================================================================


class ThisChildDecidesOnly(unittest.TestCase):
    """The predicate DECIDES and never ACTS, demonstrated by driving it and measuring the tree.

    WHAT THIS CLASS USED TO DO, AND WHY IT WAS REPLACED. It asserted over
    `inspect.getsource(...)` that four functions' text did not contain the tokens `ipd_set`,
    `set executed`, `finalize`, `shutil.move`, `git mv`, `write_text` or `subprocess`. That is a
    CHANGE DETECTOR, not a test: it breaks when the source is reformatted or a helper is renamed, it
    cannot see an action performed through a differently-spelled call (`os.replace`, `Path.rename`,
    `os.rename`, a `pathlib` write, anything reached indirectly), and it can be satisfied by moving
    a real mutation behind a name the list does not mention. It was also satisfiable by editing a
    COMMENT, since the whole function source including comments was searched.

    WHAT REPLACES IT IS AN OBSERVATION. A byte-level SNAPSHOT of the entire plans tree is taken, the
    predicate is driven over every kind of Set it can meet (eligible, unfinished, unauthored,
    parse-refused, unresolvable), and the snapshot is compared. That catches a mutation performed by
    ANY spelling, including ones nobody thought to forbid, and it cannot be quieted by a comment.

    "THE PREDICATE QUIETLY GREW A TRANSITION" is the failure being defended against, because a
    predicate that MOVES a plan turns a wrong decision from a wrong answer into a wrong ACTION.
    `76tud-dat71` owns the decision; `69sir-fof11` owns the transition and `74son-qip74` the wiring.
    """

    def _snapshot(self, root: Path) -> dict:
        """Every file under the plans tree, by relative path, with its bytes and mtime."""

        base = root / ".aw" / "records" / "plans"
        out = {}
        for path in sorted(base.rglob("*")):
            if path.is_file():
                out[str(path.relative_to(base))] = (
                    path.read_bytes(),
                    path.stat().st_mtime_ns,
                )
        return out

    def test_driving_every_decision_path_writes_NOTHING_to_the_plans_tree(self):
        """The behavioral replacement for the source-token pin, over every decision path.

        Each Set shape drives a DIFFERENT branch of `evaluate_set_retirement`, and the eligible one
        is the important one: it is the only shape on which an accidental transition would look
        CORRECT to its author, because it is the case where the runner's real transition does move the
        plan. A test that drove only refusals could not see a predicate that retired on success.
        """

        repo = _Repo()
        self.addCleanup(repo.close)
        root = repo.root
        shapes = {
            # setid -> (children, declared row tokens or None, body override or None)
            "elig": ([("aaa111", 1, "executed", "executed")], None, None),
            "unfin": ([("bbb222", 1, "approved", "pending")], None, None),
            "unauth": ([("ccc333", 1, "executed", "executed")], ["01", "02"], None),
            "noparse": (
                [("ddd444", 1, "executed", "executed")],
                None,
                f"## {rs._CHILD_IPDS_HEADING}\n\nProse only, no table.\n",
            ),
            "nokids": ([], [], None),
        }
        for setid, (children, declared, body) in shapes.items():
            for id6, order, status, bucket in children:
                _write_plan(
                    root,
                    bucket,
                    plan_id=id6,
                    set_id=setid,
                    order=order,
                    status=status,
                )
            orchestrator_body = body
            if orchestrator_body is None:
                tokens = (
                    declared
                    if declared is not None
                    else [f"{o:02d}" for _i, o, _s, _b in children]
                )
                orchestrator_body = _table(
                    ["Order", "Id", "Child", "Depends on"],
                    [[t, "x", "x", "x"] for t in tokens],
                )
            _write_plan(
                root,
                "pending",
                plan_id=f"orc{setid[:3]}",
                set_id=setid,
                order=0,
                status="approved",
                kind="orchestrator",
                body=orchestrator_body,
            )

        before = self._snapshot(root)
        self.assertTrue(before, "fixture sanity: the plans tree must not be empty")

        # Drive EVERY public entry point of the decision layer, on every shape, plus an
        # unresolvable selector. This is the set of calls a runner makes before deciding.
        verdicts = {}
        for setid in list(shapes) + ["nosuchset"]:
            m = rs.read_set_membership(root, setid)
            verdicts[setid] = rs.evaluate_set_retirement(root, setid).reason
            if m.orchestrator is not None:
                text = m.orchestrator.path.read_text(encoding="utf-8")
                rs.parse_declared_child_orders(text)
                rs.find_unauthored_child_rows(text, m)

        after = self._snapshot(root)

        # The verdicts prove the calls were not no-ops: an inert predicate would also write nothing.
        self.assertEqual(
            verdicts["elig"],
            rs.RETIRE_ELIGIBLE,
            f"fixture sanity: the eligible shape must actually be eligible, or this test proves "
            f"nothing about the path where a transition would look correct; got {verdicts}",
        )
        # FIVE distinct reasons, i.e. every outcome the predicate has: `nosuchset` reaches
        # `no-orchestrator`, which is the fifth and is why the unresolvable selector is driven too.
        self.assertEqual(
            sorted(set(verdicts.values())),
            sorted(
                {
                    rs.RETIRE_ELIGIBLE,
                    rs.RETIRE_REFUSED_UNFINISHED_CHILDREN,
                    rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS,
                    rs.RETIRE_REFUSED_NO_CHILDREN,
                    rs.RETIRE_REFUSED_NO_ORCHESTRATOR,
                }
            ),
            f"fixture sanity: the shapes must exercise EVERY outcome the predicate has, or a branch "
            f"that mutates would never be driven; got {verdicts}",
        )

        changed = sorted(set(before) ^ set(after))
        rewritten = sorted(
            name
            for name in set(before) & set(after)
            if before[name][0] != after[name][0]
        )
        touched = sorted(
            name
            for name in set(before) & set(after)
            if before[name][1] != after[name][1]
        )
        self.assertEqual((changed, rewritten, touched), ([], [], []))

        # Idempotence: deciding repeatedly gives identical verdicts
        v1 = rs.evaluate_set_retirement(root, "elig")
        v2 = rs.evaluate_set_retirement(root, "elig")
        self.assertEqual(
            (v1.eligible, v1.reason, v1.detail), (v2.eligible, v2.reason, v2.detail)
        )

        # Constants and symbols
        from agent_workflows.runners import oc as oc_runipd

        self.assertEqual({"executed"}, oc_runipd.EXECUTION_SUCCESS_STATES)
        self.assertTrue(callable(oc_runipd._set_children_all_executed))


# ==================================================================================================
# orchretire Order 02 (`69sir-fof11`): the RUNNER-OWNED ROLLUP RETIREMENT TRANSITION
#
# WHAT THIS HALF PINS, and why it is written adversarially rather than as a happy-path check.
#
# This transition DELIBERATELY OPENS A LIFECYCLE GATE: it reaches `executed` without the
# `pre-transition` E/V checkpoint and without a `begin` receipt. That is legitimate for an Order-0
# plan whose items the runner supersedes (spec `95mon-hep29` R-5/R-6, shape (b), chosen by the maintainer)
# and it is a HOLE for anything else. So the tests below spend more effort proving the gate did NOT
# open anywhere else than proving it opened where intended:
#
#   * a `Kind: child` plan is REFUSED by this route no matter its state;
#   * an orchestrator whose Set is INELIGIBLE is refused, because `Kind` alone is not authority
#     (`oc_runipd.action_for` returns `orchestrate` from `reviewed` onward, so a Kind-only route would
#     retire whatever it was handed);
#   * the ordinary `aw ipd finalize` path still produces the six `IPD-S404` findings for an
#     orchestrator, so no human-facing gate was relaxed;
#   * a WORKER-role process is refused, because that guard lives in the CLI wrappers and is NOT
#     inherited by a new transition function; and
#   * `ipd_lint.py` is byte-unchanged, which is the positive evidence that the REJECTED shape (a) was
#     not taken.
#
# The gate-parity tests exist because the maintainer accepted ONE known cost of shape (b): two
# transition paths can DRIFT. Where a gate could be SHARED AS CODE it is (`_early_recovery_result`,
# `_finalize_transaction`, `acquire_finalize_lock`), which removes it from the drift surface; what
# remains is named in `ROLLUP_SHARED_GATES`/`ROLLUP_OMITTED_GATES` and asserted here.
# ==================================================================================================


def _git(root: Path, *args: str) -> str:
    import subprocess

    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=True
    ).stdout


def _structurally_conforming_plan(
    *,
    plan_id: str,
    set_id: str,
    order: int,
    status: str,
    kind: str = "orchestrator",
    child_table: str = "",
    checklist_rows: list[str] | None = None,
    validation_rows: list[str] | None = None,
) -> str:
    """A plan built from the REAL `aw ipd scaffold` skeleton, so structural lint conforms.

    WHY NOT the lightweight `_plan_text` fixture the predicate tests use. The predicate reads four
    metadata bullets and never lints, so a four-line fixture is honest there. The TRANSITION runs
    `post-transition` lint on the committed plan, which requires every mandated H2 section and
    metadata field, so a lightweight fixture lands the transaction in `committed-incomplete` and the
    test would then be measuring the fixture rather than the transition.

    Deliberately built via `ipd_authoring.build_skeleton` rather than hand-written: the required
    section set is the scaffold's business, and a hand-copied list here would rot the first time the
    schema gains a section.

    IMPORTANT: the `E-01`/`V-01` rows are left at `pending`/`pending`, exactly as an unexecuted
    orchestrator's are. That is not laziness, it IS the fixture: the whole point of the rollup is that
    it retires a plan whose items nobody performed, so back-filling them would test nothing. It is
    also what makes `TheHumanFacingGateIsUNCHANGED` meaningful - the same fixture still produces the
    `IPD-S404` findings on the ordinary finalize path.
    """

    from agent_workflows import plans as _plans

    raw_fields: dict[str, object] = {}
    if status in _plans.RECOGNIZED:
        eff_status = status
    else:
        eff_status = "approved"
        raw_fields["Status"] = status
    approval = (
        "2026-09-06, human: approved"
        if status in ("approved", "auto-approved")
        else None
    )
    readiness = (
        "go-pending-approval"
        if status in ("reviewed", "approved", "auto-approved")
        else None
    )
    extra: dict[str, object] = {}
    if checklist_rows is not None and len(checklist_rows) > 1:
        extra["highest_e_allocated"] = f"{len(checklist_rows):02d}"
    text = str(
        RecordBuilder().plan(
            plan_role=kind,
            title=f"synthetic {kind}",
            author="tester",
            when="2026-09-06",
            set=set_id,
            order=order,
            id6=plan_id,
            status=eff_status,
            # `grandfathered` is the reserved sentinel for a plan with no machine path fence, which
            # is what an orchestrator legitimately is: it coordinates, it does not edit.
            scope_paths="grandfathered",
            item_dependencies="none",
            # planprio 17mox-xoc89: decided at first recording, as `aw ipd scaffold` now requires.
            priority="medium",
            work_kind="chore",
            approval=approval,
            # rdyreq (`75zux-dap64`, IPD-M113): reviewed/ready-to-execute requires `- Readiness:`, and
            # IPD-M107 requires the review verdict in the history that accounts for it.
            readiness=readiness,
            raw_fields=raw_fields or None,
            text_only=True,
            **extra,
        )
    )
    if child_table:
        text = text.replace(
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Id | File | What it does | Depends on |\n"
            "|---|---|---|---|---|\n"
            "| 01 | `c0ch01` | TODO child plan filename | TODO what it does. | none |\n",
            child_table + "\n",
        )
    if checklist_rows is not None:
        exec_body = "\n\n".join(checklist_rows)
        import re

        pattern = re.compile(
            r"### Task group 1: TODO\n\n- \[ \] E-01 CONFIRM c0ch01 REACHED executed.*?(?=\n\n##|\Z)",
            re.DOTALL,
        )
        text = pattern.sub(
            f"### Task group 1: Child confirmation\n\n{exec_body}\n", text
        )
    if validation_rows is not None:
        valid_body = "\n\n".join(validation_rows)
        import re

        pattern_v = re.compile(
            r"- \[ \] V-01 validates E-01.*?(?=\n\n##|\Z)",
            re.DOTALL,
        )
        text = pattern_v.sub(f"{valid_body}\n", text)
    return text


def _write_conforming_plan(root: Path, bucket: str, **kw) -> Path:
    import re
    from agent_workflows import plans as _plans

    _ensure_schema_2(root)
    plan_id = kw["plan_id"]
    _clear_existing_plan_id(root, plan_id)
    set_id = kw["set_id"]
    order = kw["order"]
    status = kw["status"]
    kind = kw.get("kind", "orchestrator")
    child_table = kw.get("child_table", "")
    checklist_rows = kw.get("checklist_rows")
    validation_rows = kw.get("validation_rows")

    raw_fields: dict[str, object] = {}
    if status in _plans.RECOGNIZED:
        eff_status = status
    else:
        eff_status = "approved"
        raw_fields["Status"] = status
    approval = (
        "2026-09-06, human: approved"
        if status in ("approved", "auto-approved")
        else None
    )
    readiness = (
        "go-pending-approval"
        if status in ("reviewed", "approved", "auto-approved")
        else None
    )
    extra: dict[str, object] = {}
    if checklist_rows is not None and len(checklist_rows) > 1:
        extra["highest_e_allocated"] = f"{len(checklist_rows):02d}"
    path = RecordBuilder(root).plan(
        plan_role=kind,
        title=f"synthetic {kind}",
        slug="synthetic",
        author="tester",
        when="2026-09-06",
        set=set_id,
        order=order,
        id6=plan_id,
        status=eff_status,
        disposition=bucket,
        scope_paths="grandfathered",
        item_dependencies="none",
        priority="medium",
        work_kind="chore",
        approval=approval,
        readiness=readiness,
        raw_fields=raw_fields or None,
        **extra,
    )
    assert isinstance(path, Path)
    text = path.read_text(encoding="utf-8")
    if child_table:
        text = text.replace(
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Id | File | What it does | Depends on |\n"
            "|---|---|---|---|---|\n"
            "| 01 | `c0ch01` | TODO child plan filename | TODO what it does. | none |\n",
            child_table + "\n",
        )
    if checklist_rows is not None:
        exec_body = "\n\n".join(checklist_rows)
        pattern = re.compile(
            r"### Task group 1: TODO\n\n- \[ \] E-01 CONFIRM c0ch01 REACHED executed.*?(?=\n\n##|\Z)",
            re.DOTALL,
        )
        text = pattern.sub(
            f"### Task group 1: Child confirmation\n\n{exec_body}\n", text
        )
    if validation_rows is not None:
        valid_body = "\n\n".join(validation_rows)
        pattern_v = re.compile(
            r"- \[ \] V-01 validates E-01.*?(?=\n\n##|\Z)",
            re.DOTALL,
        )
        text = pattern_v.sub(f"{valid_body}\n", text)
    path.write_text(text, encoding="utf-8")
    return path


def _init_git_repo(root: Path) -> None:
    import subprocess

    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True)
    # Mirror the real repo: lifecycle control state is gitignored, so writing a journal/lock never
    # dirties the tree.
    (root / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")


class RollupTransitionCase(unittest.TestCase):
    """A git-backed throwaway repo holding one real Set, for the TRANSITION (not the predicate).

    Git-backed rather than a bare temp dir because the transition makes a real path-scoped commit,
    takes a real lock, and writes a real journal; a fixture that stubbed git would prove nothing about
    the gates this plan's whole risk lives in.
    """

    def setUp(self) -> None:
        support.declare_execution_role(self)
        import tempfile as _tf

        from agent_workflows import ipd_lifecycle as LC

        self._tmp = _tf.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        # A per-case checkout at a fresh path must not read a previous case's memoized control root.
        LC.clear_checkout_control_root_cache()
        self.addCleanup(LC.clear_checkout_control_root_cache)
        _init_git_repo(self.root)

    def make_set(
        self,
        setid: str,
        children: list[tuple[str, int, str, str]],
        *,
        orchestrator_status: str = "approved",
        orchestrator_id: str = "orc000",
        declared_rows: list[str] | None = None,
        untyped_checklist: bool = False,
    ) -> Path:
        """Write a Set and commit it. Returns the orchestrator's path.

        Both the orchestrator AND the children use the structurally-conforming scaffold, because the
        `Kind: child` refusal tests aim the rollup route at a real child plan and the human-gate test
        runs the ordinary finalize on one.
        """

        for id6, order, status, bucket in children:
            _write_conforming_plan(
                self.root,
                bucket,
                plan_id=id6,
                set_id=setid,
                order=order,
                status=status,
                kind="child",
            )
        cells = ["Order", "Id", "Child", "Depends on"]
        if declared_rows is not None:
            rows = []
            for tok in declared_rows:
                matching = [c for c in children if f"{c[1]:02d}" == tok]
                cid = matching[0][0] if matching else "x"
                rows.append(
                    [tok, cid, f"child {tok}", "none" if tok in ("01", "1") else "01"]
                )
        else:
            rows = [
                [
                    f"{order:02d}",
                    id6,
                    f"child {order:02d}",
                    "none" if order == 1 else "01",
                ]
                for id6, order, _s, _b in children
            ]
        checklist_rows = None
        validation_rows = None
        if untyped_checklist:
            checklist_rows = [
                "- [ ] E-01 TODO one observable action.\n  - Depends on: none\n  - Expected outcome: TODO observable result.\n  - Execution state: pending"
            ]
            validation_rows = [
                "- [ ] V-01 validates E-01\n  - Required evidence: TODO falsifiable evidence.\n  - Observed evidence:\n  - Result: pending"
            ]
        elif children:
            checklist_rows = [
                f"- [ ] E-{order:02d} CONFIRM {id6} REACHED executed\n  - Depends on: {'none' if idx == 0 else f'E-{children[idx-1][1]:02d}'}\n  - Expected outcome: {id6} reached executed\n  - Execution state: pending"
                for idx, (id6, order, _s, _b) in enumerate(children)
            ]
            validation_rows = [
                f"- [ ] V-{order:02d} validates E-{order:02d}\n  - Required evidence: {id6} reached executed\n  - Observed evidence:\n  - Result: pending"
                for id6, order, _s, _b in children
            ]
        orch = _write_conforming_plan(
            self.root,
            "pending",
            plan_id=orchestrator_id,
            set_id=setid,
            order=0,
            status=orchestrator_status,
            kind="orchestrator",
            child_table=_table(cells, rows),
            checklist_rows=checklist_rows,
            validation_rows=validation_rows,
        )
        import subprocess

        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "set"], cwd=self.root, check=True)
        return orch

    def retire(self, orch: Path, setid: str, **kw):
        from agent_workflows import ipd_lifecycle as LC

        kw.setdefault("actor", "aw oc run model=test")
        kw.setdefault("run_id", "run-20260906T000000Z-1")
        # env is passed EXPLICITLY as a non-worker mapping: the suite itself may run inside a managed
        # lane (this very plan was executed in one, with AW_EXECUTION_ROLE=worker set), and a test
        # that silently read os.environ would then refuse for the wrong reason and pass vacuously.
        kw.setdefault("env", {})
        return LC.retire_orchestrator(self.root, orch, setid=setid, **kw)


class RollupRetiresAnEligibleSet(RollupTransitionCase):
    """V-01, the intended opening: an eligible Set retires with NO `IPD-S404` findings."""

    def test_an_eligible_set_retires_and_lands_in_executed(self):
        from agent_workflows import ipd_lifecycle as LC

        orch = self.make_set(
            "good",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "executed", "executed"),
            ],
        )

        # 1. Dry run evaluates every gate and mutates nothing
        before = orch.read_text(encoding="utf-8")
        head_before = _git(self.root, "rev-parse", "HEAD").strip()
        res_dry = self.retire(orch, "good", apply=False)
        self.assertEqual(res_dry.exit_code, LC.EXIT_OK, res_dry.message)
        self.assertIsNone(res_dry.commit)
        self.assertTrue(orch.is_file())
        self.assertEqual(orch.read_text(encoding="utf-8"), before)
        self.assertEqual(_git(self.root, "rev-parse", "HEAD").strip(), head_before)

        # 2. Execution applies transition, path-scoped, and moves plan to executed/
        (self.root / "someone_elses.py").write_text("# not mine\n", encoding="utf-8")
        res = self.retire(orch, "good", apply=True)
        self.assertEqual(res.exit_code, LC.EXIT_OK, f"{res.message} {res.findings}")
        self.assertEqual([f for f in res.findings if "IPD-S404" in f], [])

        dest = (
            self.root
            / ".aw"
            / "records"
            / "plans"
            / "executed"
            / "20260906-good-00-orc000-synthetic.ipd.md"
        )
        self.assertTrue(
            dest.is_file(), "the retired orchestrator must land in executed/"
        )
        self.assertFalse(orch.is_file(), "it must not remain in pending/")
        assert_field(dest, "status", "executed")
        assert res.commit is not None

        committed = _git(
            self.root, "show", "--name-only", "--format=", res.commit
        ).split()
        self.assertNotIn("someone_elses.py", committed)
        for path in committed:
            self.assertTrue(
                path.startswith(".aw/records/plans/")
                or path == ".aw/records/meta/orc000.jsonl"
            )
        self.assertTrue((self.root / "someone_elses.py").is_file())
        self.assertEqual(
            _git(self.root, "status", "--porcelain", "--", "someone_elses.py").strip(),
            "?? someone_elses.py",
        )


class TheGateDoesNotOpenForOrdinaryPlans(RollupTransitionCase):
    """V-01/V-05, THE REGRESSION THAT MATTERS MOST: the exemption must not widen.

    THIS TRANSITION DELIBERATELY OPENS A LIFECYCLE GATE. It reaches `executed` without the
    pre-transition E/V checkpoint and without a `begin` receipt, which is legitimate for an Order-0
    plan whose items the runner supersedes (spec `95mon-hep29` R-5/R-6, shape (b)) and is a HOLE for
    anything else. So these tests spend more effort proving the gate did NOT open elsewhere than
    proving it opened where intended.

    ONE TABLE replaces four refusal tests (a child by the rollup route, a child in an eligible Set, an
    ineligible orchestrator, an unauthored-rows orchestrator, an already-terminal orchestrator, and a
    forged verdict). Each aimed `retire_orchestrator` at one target and asserted a typed finding.

    EVERY REFUSAL REASON KEEPS ITS OWN ROW, AND THE ROW NAMES THE REASON. Retirement is a safety gate,
    so `assertFalse(ok)` is never sufficient: a gate that refused everything for one generic reason
    would be indistinguishable from the correct behavior in a boolean test, and a gate whose reasons
    drifted would send a human to fix the wrong thing. Each row additionally asserts the plan was left
    BYTE-UNCHANGED and IN PLACE, so a refusal that has already performed the transition is not
    accepted as a refusal.

    THE TWO MEASURED-BYPASS TESTS ARE KEPT SEPARATE, below, and each says why: they assert the EXACT
    finding tuple (nothing else may mask the Kind gate) against targets built outside `make_set`, and
    one of them records a real reproduction in which an evidence-free plan reached `executed/`.
    """

    #: (case, the target to aim the route at, the setid to pass, the Set to build, the orchestrator's
    #:  status, declared row tokens, whether to hand in a forged verdict, the EXACT typed finding
    #:  expected, a message substring or None, why this row exists)
    GATES = (
        (
            "an `executed` CHILD plan, by the rollup route",
            "child",
            "kid",
            [("aaa111", 1, "executed", "executed")],
            "approved",
            None,
            False,
            "ROLLUP_REFUSED_NOT_ORCHESTRATOR",
            "not an orchestrator",
            "THE KIND GATE. `retire_orchestrator` must refuse anything that is not an Order-0 "
            "orchestrator, because the exemption it carries (no E/V checkpoint, no receipt) is only "
            "legitimate for a plan whose items the runner supersedes",
        ),
        (
            "a CHILD of an ELIGIBLE Set, where nothing else is wrong",
            "child",
            "kid2",
            [("aaa111", 1, "executed", "executed")],
            "approved",
            None,
            False,
            "ROLLUP_REFUSED_NOT_ORCHESTRATOR",
            None,
            "THE DANGEROUS SHAPE: the Set IS eligible and the actor IS valid, so only `Kind` differs. "
            "A Kind check that ran only after something else had already failed would pass a "
            "happy-path test and still be a hole",
        ),
        (
            "an orchestrator whose Set has an UNFINISHED child",
            "orchestrator",
            "unfin",
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "approved", "pending"),
            ],
            "approved",
            None,
            False,
            "ROLLUP_REFUSED_SET_INELIGIBLE",
            "bbb222",
            "F-9: `Kind: orchestrator` ALONE IS NOT AUTHORITY. `action_for` returns `orchestrate` "
            "from `reviewed` onward, so a Kind-only route would retire an orchestrator whose children "
            "are still in flight. The eligibility verdict is required IN the transition, not merely "
            "from a well-behaved caller, and the message must NAME the child being waited on",
        ),
        (
            "an orchestrator with an UNAUTHORED child row",
            "orchestrator",
            "unauth",
            [("aaa111", 1, "executed", "executed")],
            "approved",
            ["01", "03+"],
            False,
            "ROLLUP_REFUSED_SET_INELIGIBLE",
            "03+",
            "the `rununify`/`25fuk-xir76` case reaching the TRANSITION rather than only the predicate. "
            "Every child that EXISTS is executed here, so a transition that trusted child statuses "
            "alone would retire this parent while declared work is unaccounted for",
        ),
        (
            "an orchestrator that is ALREADY `executed`",
            "orchestrator",
            "done",
            [("aaa111", 1, "executed", "executed")],
            "executed",
            None,
            False,
            "ROLLUP_REFUSED_ALREADY_TERMINAL",
            None,
            "a terminal plan must not be re-transitioned: doing so would append a SECOND history "
            "entry claiming a retirement that already happened, and would move a file that is "
            "already at its destination",
        ),
        (
            "an eligible Set with a FORGED ineligible verdict handed in",
            "orchestrator",
            "hand",
            [("aaa111", 1, "executed", "executed")],
            "approved",
            None,
            True,
            "ROLLUP_REFUSED_SET_INELIGIBLE",
            None,
            "A SUPPLIED VERDICT IS VALIDATED, NOT TRUSTED. A caller may hand in a decision to avoid "
            "recomputing it, and the direction tested here is the SAFE one (a refusal is honored). "
            "The dangerous direction, a forged ELIGIBLE verdict, is covered by the ineligible-Set row "
            "above, which recomputes and refuses regardless of what a caller believes",
        ),
        (
            "an eligible Set whose orchestrator has UNTYPED checklist rows",
            "orchestrator",
            "untypedrows",
            [("aaa111", 1, "executed", "executed")],
            "approved",
            None,
            False,
            "ROLLUP_REFUSED_NONCONFORMING_ROWS",
            "not a typed child-tracking row",
            "THE ROW CONFORMANCE GATE (IPD-S407). An orchestrator carrying untyped or un-child-covered "
            "items must be refused before reaching executed/ via rollup (spec 95mon-hep29 / IPD 69mah-cuq26 E-02)",
        ),
    )

    def test_every_gate_refuses_its_own_target_for_its_own_typed_reason(self):
        from agent_workflows import ipd_lifecycle as LC
        from agent_workflows import runner_shared as rs

        wrong = []
        for (
            case,
            target,
            setid,
            children,
            orchestrator_status,
            declared,
            forge,
            finding,
            message_substring,
            why,
        ) in self.GATES:
            self.setUp()
            orch = self.make_set(
                setid,
                children,
                orchestrator_status=orchestrator_status,
                declared_rows=declared,
                untyped_checklist=(finding == "ROLLUP_REFUSED_NONCONFORMING_ROWS"),
            )
            if target == "child":
                id6, order, _status, bucket = children[0]
                plan = (
                    self.root
                    / ".aw"
                    / "records"
                    / "plans"
                    / bucket
                    / f"20260906-{setid}-{order:02d}-{id6}-synthetic.ipd.md"
                )
            else:
                plan = orch
            before = plan.read_text(encoding="utf-8")
            head = _git(self.root, "rev-parse", "HEAD").strip()
            kwargs = {}
            if forge:
                kwargs["eligibility"] = rs.RetirementDecision(
                    eligible=False,
                    reason=rs.RETIRE_REFUSED_UNFINISHED_CHILDREN,
                    setid=setid,
                    detail="caller says no",
                )
            res = self.retire(plan, setid, apply=True, **kwargs)
            expected_finding = getattr(LC, finding)
            problems = []
            if res.exit_code != LC.EXIT_FINDINGS:
                problems.append(
                    f"exit code is {res.exit_code!r}, expected EXIT_FINDINGS "
                    f"({LC.EXIT_FINDINGS!r}); message: {res.message!r}"
                )
            if expected_finding not in res.findings:
                problems.append(
                    f"the typed finding {expected_finding!r} is absent; got {res.findings!r}. A gate "
                    "that refuses for the WRONG reason sends a human to fix the wrong thing"
                )
            if message_substring is not None and message_substring not in res.message:
                problems.append(
                    f"the message must contain {message_substring!r}; it said {res.message!r}"
                )
            # A REFUSAL THAT HAS ALREADY ACTED IS NOT A REFUSAL.
            if not plan.is_file():
                problems.append(
                    "the plan LEFT its directory, so the transition happened despite the refusal"
                )
            elif plan.read_text(encoding="utf-8") != before:
                problems.append(
                    "the plan's BYTES changed, so a status edit was applied despite the refusal"
                )
            if _git(self.root, "rev-parse", "HEAD").strip() != head:
                problems.append(
                    "HEAD ADVANCED, so a lifecycle commit was made despite the refusal"
                )
            if problems:
                wrong.append(
                    f"  {case} (target={target}, setid={setid!r}):\n"
                    + "".join(f"    - {p}\n" for p in problems)
                    + f"    this row exists because: {why}"
                )
        self.assertEqual(
            wrong,
            [],
            f"{len(wrong)} of {len(self.GATES)} rollup gates did not refuse correctly. THIS IS THE "
            "REGRESSION THAT MATTERS MOST in this file: `retire_orchestrator` reaches `executed` with "
            "NO pre-transition E/V checkpoint and NO begin receipt, which is legitimate only for an "
            "Order-0 plan whose items the runner supersedes and is a HOLE for anything else. FIX: a "
            "row that stopped refusing means an ordinary plan can now reach `executed/` with no "
            "evidence at all, and the KIND rows are the severe ones, because a widened Kind gate was "
            "MEASURED to carry an approved, evidence-free child of another Set to `executed` (see "
            "`test_a_child_of_ANOTHER_set_cannot_ride_an_eligible_sets_verdict`). If the plan MOVED or "
            "HEAD ADVANCED while the finding was still reported, the gate refuses too late: it is "
            f"reporting a refusal it has already overridden.\n" + "\n".join(wrong),
        )

    def test_a_child_of_ANOTHER_set_cannot_ride_an_eligible_sets_verdict(self):
        """Kept separate: the MEASURED bypass, with its reproduction transcript recorded inline.

        THE ACTUAL BYPASS, measured. This is the strongest test in the module, and it stays its own
        test for two reasons a row cannot carry: it asserts the EXACT finding tuple (only the Kind gate
        may refuse this shape), and its victim belongs to a DIFFERENT Set than the `setid` argument
        names, which is the whole point and is not expressible in a table keyed on one Set.

        MEASURED DURING EXECUTION, not hypothesised. Widening the Kind gate and pointing the route at
        a child of the SAME Set is contained by the eligibility gate (an unexecuted child makes its
        own Set ineligible, so the call refuses for that reason instead). That containment is real but
        it is ACCIDENTAL, and relying on it would have left the suite blind to the shape that actually
        works: name an ELIGIBLE Set as `setid` while pointing `plan_path` at an approved,
        evidence-free child of a DIFFERENT Set. Reproduced with the Kind gate widened:

            exit_code = 0
            message   = finalized vvv999 -> executed at a4e30f98c3d8
            VICTIM REACHED executed/ WITHOUT EVIDENCE = True
              its Status: '- Status: executed'
              its E-01 : '  - Execution state: pending'

        So `setid` and `plan_path` are two SEPARATE inputs and nothing correlates them except the Kind
        gate. That is why the Kind gate is load-bearing and why this test exists: it is the one that
        fails on the widening edit with no other gate able to mask it.
        """

        from agent_workflows import ipd_lifecycle as LC
        from agent_workflows import runner_shared as rs

        # An ELIGIBLE Set, whose verdict an attacker would like to borrow.
        self.make_set("clean", [("aaa111", 1, "executed", "executed")])
        self.assertTrue(rs.evaluate_set_retirement(self.root, "clean").eligible)
        # The victim: approved, pending, evidence-free, and in a DIFFERENT Set.
        victim = _write_conforming_plan(
            self.root,
            "pending",
            plan_id="vvv999",
            set_id="other",
            order=1,
            status="approved",
            kind="child",
        )
        import subprocess

        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "victim"], cwd=self.root, check=True
        )
        before = victim.read_text(encoding="utf-8")
        assert_field(victim, "status", "approved")
        self.assertIn("- Execution state: pending", before)

        res = self.retire(victim, "clean", apply=True)
        self.assertEqual(res.exit_code, LC.EXIT_FINDINGS, res.message)
        self.assertEqual(
            res.findings,
            (LC.ROLLUP_REFUSED_NOT_ORCHESTRATOR,),
            "ONLY the Kind gate can refuse this shape; if it stops refusing, an evidence-free plan "
            "reaches executed (measured: it did)",
        )
        self.assertTrue(victim.is_file(), "the victim must stay in pending/")
        self.assertEqual(victim.read_text(encoding="utf-8"), before)
        self.assertFalse(
            (
                self.root
                / ".aw/records/plans/executed/20260906-other-01-vvv999-synthetic.ipd.md"
            ).exists(),
            "an ordinary plan must never reach executed/ through the rollup route",
        )


class TheHumanFacingGateIsUNCHANGED(RollupTransitionCase):
    """V-01: `aw ipd finalize` on an orchestrator STILL faces the E/V requirement.

    This is the assertion that proves the opening is confined to the runner-owned route. If a human
    (or an agent) runs the ordinary finalize on an orchestrator, the six `IPD-S404` findings must
    still appear exactly as they do today.
    """

    def test_the_ordinary_finalize_still_refuses_orchestrator_and_child_without_evidence(
        self,
    ):
        from agent_workflows import ipd_lifecycle as LC

        # 1. Orchestrator with receipt still faces E/V checkpoint on ordinary finalize
        orch = self.make_set("human", [("aaa111", 1, "executed", "executed")])
        from agent_workflows import coverage_record

        coverage_record.write(orch, "pass", model="fixture", tool="test")
        begin = LC.begin(
            self.root, orch, "tester/probe", timestamp="2026-09-06T00:00:00Z"
        )
        self.assertEqual(begin.exit_code, LC.EXIT_OK, begin.message)
        res = LC.finalize(self.root, orch, "tester/probe", "probe", apply=True)
        self.assertEqual(res.exit_code, LC.EXIT_FINDINGS, res.message)
        s404 = [f for f in res.findings if "IPD-S404" in f]
        self.assertTrue(s404, f"the E/V checkpoint must still fire: {res.findings}")
        self.assertTrue(orch.is_file(), "the plan must be left unmoved")

        # 2. Child plan without evidence is refused by ordinary finalize
        self.make_set("kidgate", [("aaa111", 1, "approved", "pending")])
        child = (
            self.root
            / ".aw"
            / "records"
            / "plans"
            / "pending"
            / "20260906-kidgate-01-aaa111-synthetic.ipd.md"
        )
        res2 = LC.finalize(self.root, child, "tester/probe", "probe", apply=True)
        self.assertNotEqual(res2.exit_code, LC.EXIT_OK)
        self.assertTrue(child.is_file())


class TheHonestTerminalRecord(RollupTransitionCase):
    """V-04 (spec R-4): the history entry says RETIRED, names the run and the children."""

    def test_honest_terminal_record_history_entry_and_actor(self):
        from agent_workflows import ipd_lifecycle as LC
        from agent_workflows import ipd_lint as L
        from agent_workflows import ipd_schema as S

        # Pure message helper
        msg = LC.rollup_history_message(
            setid="s1", run_id="run-x", children=["c1", "c2"]
        )
        self.assertIn("RETIRED", msg)
        self.assertIn("s1", msg)
        self.assertIn("run-x", msg)
        self.assertIn("c1, c2", msg)
        self.assertIn("NOT performed", msg)
        self.assertIn(
            "unrecorded run",
            LC.rollup_history_message(setid="s1", run_id=None, children=["c1"]),
        )

        # Parenthesized actor refused before mutation
        orch_p = self.make_set("paren", [("aaa111", 1, "executed", "executed")])
        head = _git(self.root, "rev-parse", "HEAD").strip()
        res_p = self.retire(
            orch_p, "paren", apply=True, actor="aw oc run (orchestrator rollup)"
        )
        self.assertEqual(res_p.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertIn("parenthesis", res_p.message)
        self.assertTrue(orch_p.is_file())
        self.assertEqual(_git(self.root, "rev-parse", "HEAD").strip(), head)

        # Retired text & attribution lint
        setid = "hist"
        orch = self.make_set(
            setid,
            [
                ("aaa111", 1, "executed", "executed"),
                ("bbb222", 2, "executed", "executed"),
            ],
        )
        res = self.retire(orch, setid, apply=True)
        self.assertEqual(res.exit_code, 0, f"{res.message} {res.findings}")
        dest = (
            self.root
            / ".aw"
            / "records"
            / "plans"
            / "executed"
            / f"20260906-{setid}-00-orc000-synthetic.ipd.md"
        )
        from agent_workflows import artifact_meta as _am

        text = dest.read_text(encoding="utf-8")
        hist = _am.history("orc000", project_context=_am.legacy_context(self.root))
        ev = next(
            e for e in hist if e.get("op") == "transition" and e.get("to") == "executed"
        )
        line = str(ev.get("message") or "")
        self.assertIn("RETIRED", line)
        self.assertIn("rollup", line)
        self.assertIn("run-20260906T000000Z-1", line)
        self.assertIn("aaa111", line)
        self.assertIn("bbb222", line)
        self.assertIn("NOT performed", line)
        self.assertIn("not executed by an agent", line)
        for claim in (
            "all E-* performed",
            "every V-* verified",
            "was executed by an agent",
            "validated by an agent",
        ):
            self.assertNotIn(claim, line)
        self.assertIn("- Execution state: pending", text)
        self.assertIn("- Result: pending", text)
        self.assertIn("- [ ] E-01", text)

        lint = L.lint_file(dest, checkpoint="post-transition")
        attribution = [d for d in lint.diagnostics if d.code == "IPD-S406"]
        self.assertEqual(attribution, [])
        self.assertEqual(lint.disposition, S.DISPOSITION_CONFORMING)


class NoReceiptIsRequiredAndNoneIsLeftBehind(RollupTransitionCase):
    """V-03 (spec R-6): the receipt gate is resolved, and no false evidence is created."""

    def test_no_receipt_required_or_left_behind_and_lifecycle_paths_safe(self):
        from agent_workflows import ipd_lifecycle as LC

        # Consequence recorded in omitted gates
        self.assertIn("scope-delta-reconciliation", LC.ROLLUP_OMITTED_GATES)
        reason = LC.ROLLUP_OMITTED_GATES["scope-delta-reconciliation"]
        self.assertIn("base_head", reason)
        self.assertIn("no scope reconciliation", reason)
        self.assertIn("begin-receipt-requirement", LC.ROLLUP_OMITTED_GATES)

        # Rollup succeeds with no receipt and leaves none behind; only owned paths changed
        orch = self.make_set("owned", [("aaa111", 1, "executed", "executed")])
        self.assertFalse(LC.receipt_path_for(self.root, "orc000").exists())
        res = self.retire(orch, "owned", apply=True)
        self.assertEqual(res.exit_code, 0, res.message)
        self.assertNotIn("no begin receipt", res.message)
        self.assertFalse(LC.receipt_path_for(self.root, "orc000").exists())
        rdir = LC.receipt_dir(self.root)
        leftovers = (
            [p.name for p in rdir.iterdir() if "orc000" in p.name]
            if rdir.is_dir()
            else []
        )
        self.assertEqual(leftovers, [])

        changed = set(
            _git(
                self.root,
                "show",
                "--name-only",
                "--no-renames",
                "--format=",
                res.commit,
            ).split()
        )
        expected = {
            ".aw/records/plans/pending/20260906-owned-00-orc000-synthetic.ipd.md",
            ".aw/records/plans/executed/20260906-owned-00-orc000-synthetic.ipd.md",
            ".aw/records/meta/orc000.jsonl",
        }
        self.assertTrue(expected <= changed)
        self.assertEqual(changed - expected, set())
        self.assertNotIn(".aw/records/plans/INDEX.json", changed)
        self.assertNotIn(".aw/records/plans/INDEX.md", changed)
        # Plan `85bek-qan38` (spec `45xew-rij49` AC-26): the retirement writes no INDEX file to disk either.
        for name in ("INDEX.json", "INDEX.md"):
            self.assertFalse(
                (self.root / ".aw" / "records" / "plans" / name).exists(),
                f"the retirement created {name}",
            )

        # Dirty orchestrator refused
        orch_d = self.make_set("dirty", [("aaa111", 1, "executed", "executed")])
        orch_d.write_text(
            orch_d.read_text(encoding="utf-8") + "\nsomeone else was editing this\n",
            encoding="utf-8",
        )
        head = _git(self.root, "rev-parse", "HEAD").strip()
        res_d = self.retire(orch_d, "dirty", apply=True)
        self.assertEqual(res_d.exit_code, LC.EXIT_FINDINGS, res_d.message)
        self.assertIn(LC.ROLLUP_REFUSED_UNOWNED_EDIT, res_d.findings)
        self.assertIn("someone else", orch_d.read_text(encoding="utf-8"))
        self.assertEqual(_git(self.root, "rev-parse", "HEAD").strip(), head)


class TheWorkerRoleIsRefused(RollupTransitionCase):
    """V-06 (E-06): the refusal is NOT inherited, so it is asserted on THIS path.

    `worker_role_active` is called in the CLI wrappers `run_begin` (`ipd_lifecycle.py:2223`) and
    `run_finalize` (`:2403`), NOT inside `finalize()`. A new transition function therefore starts with
    NO role guard at all, and a managed worker could create lifecycle authority through it. Only a
    test on this path can show the guard is actually here.
    """

    def test_worker_role_is_refused_and_coordinator_unaffected(self):
        from agent_workflows import ipd_lifecycle as LC
        from unittest import mock

        # Coordinator role unaffected
        orch_c = self.make_set("crole", [("aaa111", 1, "executed", "executed")])
        for env in ({}, {LC.EXECUTION_ROLE_ENV: "coordinator"}):
            res_c = self.retire(orch_c, "crole", apply=False, env=env)
            self.assertEqual(res_c.exit_code, LC.EXIT_OK, res_c.message)

        # Worker role performs no transition
        orch = self.make_set("wrole", [("aaa111", 1, "executed", "executed")])
        before = orch.read_text(encoding="utf-8")
        head = _git(self.root, "rev-parse", "HEAD").strip()
        res = self.retire(
            orch,
            "wrole",
            apply=True,
            env={LC.EXECUTION_ROLE_ENV: LC.ROLE_WORKER},
        )
        self.assertEqual(res.exit_code, LC.EXIT_CANNOT_RUN, res.message)
        self.assertIn("AW-LIFECYCLE-ROLE-001", res.message)
        self.assertIn(LC.ROLLUP_REFUSED_WORKER_ROLE, res.findings)
        self.assertTrue(orch.is_file())
        self.assertEqual(orch.read_text(encoding="utf-8"), before)
        self.assertEqual(_git(self.root, "rev-parse", "HEAD").strip(), head)
        self.assertEqual(_git(self.root, "status", "--porcelain").strip(), "")

        # Role refusal is the first gate (tested over non-orchestrator + invalid actor)
        child = (
            self.root
            / ".aw"
            / "records"
            / "plans"
            / "executed"
            / "20260906-wrole-01-aaa111-synthetic.ipd.md"
        )
        res_first = self.retire(
            child,
            "wrole",
            apply=True,
            actor="",
            env={LC.EXECUTION_ROLE_ENV: LC.ROLE_WORKER},
        )
        self.assertIn(LC.ROLLUP_REFUSED_WORKER_ROLE, res_first.findings)
        self.assertNotIn(LC.ROLLUP_REFUSED_NOT_ORCHESTRATOR, res_first.findings)

        # Reuses canonical refusal message
        sentinel = "AW-SENTINEL-ROLE-PATCHED: this text exists only in the constant"
        with mock.patch.object(LC, "LIFECYCLE_ROLE_ERROR", sentinel):
            res_canon = self.retire(
                orch,
                "wrole",
                apply=True,
                env={LC.EXECUTION_ROLE_ENV: LC.ROLE_WORKER},
            )
        self.assertEqual(res_canon.exit_code, LC.EXIT_CANNOT_RUN, res_canon.message)
        self.assertIn(sentinel, res_canon.message)
        self.assertIn(LC.ROLLUP_REFUSED_WORKER_ROLE, res_canon.findings)


class TheSharedGatesActuallyFireOnTheRollupPath(RollupTransitionCase):
    """V-02, the BEHAVIORAL half: the gates are not merely declared and called, they WORK here.

    `GateParityBetweenTheTwoPaths` asserts the declaration and the shared call sites, which is a
    source-level claim. These tests exercise the gates at RUNTIME on the rollup path, because "the
    function name appears in the source" and "the lock is actually held while the plan moves" are
    different claims and only the second one protects a concurrent runner.
    """

    def test_lock_lint_and_empty_actor_gates(self):
        from agent_workflows import ipd_lifecycle as LC
        from agent_workflows import ipd_lint as L
        from unittest import mock
        import json
        import os

        # Lock blocks rollup
        orch = self.make_set("locked", [("aaa111", 1, "executed", "executed")])
        lock = LC.finalize_lock_path(self.root)
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text(
            json.dumps({"plan_id": "someone-else", "pid": os.getppid()}),
            encoding="utf-8",
        )
        # The refusal is what is under test, not the production wait budget: without this the test
        # sat out the full 120s FINALIZE_LOCK_WAIT_SECONDS, making it by far the slowest test in the
        # fast suite (measured 120.25s; next slowest 13s).
        with mock.patch.object(LC, "FINALIZE_LOCK_WAIT_SECONDS", 0.5):
            res = self.retire(orch, "locked", apply=True)
        self.assertEqual(res.exit_code, LC.EXIT_CANNOT_RUN, res.message)
        self.assertIn("writer lock held by active PID", res.message)
        self.assertTrue(orch.is_file(), "a lock-refused rollup must not move the plan")
        lock.unlink()

        # Empty actor refused
        orch_na = self.make_set("noactor", [("aaa111", 1, "executed", "executed")])
        for actor in ("", "   "):
            res_na = self.retire(orch_na, "noactor", apply=True, actor=actor)
            self.assertEqual(res_na.exit_code, LC.EXIT_CANNOT_RUN)
            self.assertIn("non-empty --actor", res_na.message)
            self.assertTrue(orch_na.is_file())

        # Post-transition lint gates rollup
        orch_pl = self.make_set("postl", [("aaa111", 1, "executed", "executed")])
        real_lint = L.lint_file

        def failing(path, checkpoint="author", **kw):
            if checkpoint == "post-transition":
                return L.LintResult(
                    "error",
                    [
                        L.Diagnostic(
                            0, 0, "IPD-TEST", "injected post-transition failure"
                        )
                    ],
                )
            return real_lint(path, checkpoint=checkpoint, **kw)

        with mock.patch.object(L, "lint_file", failing):
            res_pl = self.retire(orch_pl, "postl", apply=True)
        self.assertEqual(res_pl.exit_code, LC.EXIT_FINDINGS, res_pl.message)
        self.assertIn("COMMITTED-INCOMPLETE", res_pl.message)

    def test_committed_incomplete_rollup_remains_unreachable_control(self):
        """E-08: committed-incomplete orchestrator is refused as already-terminal under both apply=False and apply=True."""
        from unittest import mock
        from agent_workflows import ipd_lifecycle as LC
        from agent_workflows import ipd_lint as L

        orch = self.make_set("cictl", [("aaa111", 1, "executed", "executed")])
        real_lint = L.lint_file

        def failing(path, checkpoint="author", **kw):
            if checkpoint == "post-transition":
                return L.LintResult(
                    "error",
                    [
                        L.Diagnostic(
                            0, 0, "IPD-TEST", "injected post-transition failure"
                        )
                    ],
                )
            return real_lint(path, checkpoint=checkpoint, **kw)

        # 1. Wedge into committed-incomplete via post-transition lint error
        with mock.patch.object(L, "lint_file", failing):
            res_wedge = self.retire(orch, "cictl", apply=True)
        self.assertEqual(res_wedge.exit_code, LC.EXIT_FINDINGS)
        j1 = LC.read_finalize_journal(self.root, "orc000")
        self.assertIsNotNone(j1)
        self.assertEqual(j1["phase"], LC.PHASE_COMMITTED_INCOMPLETE)

        orch_exec = self.root / ".aw/records/plans/executed" / orch.name
        self.assertTrue(orch_exec.is_file())

        # 2. Both apply=False and apply=True return EXIT_FINDINGS with ROLLUP_REFUSED_ALREADY_TERMINAL
        # and preserve the journal in committed-incomplete.
        res_preview = self.retire(orch_exec, "cictl", apply=False)
        self.assertEqual(res_preview.exit_code, LC.EXIT_FINDINGS)
        self.assertEqual(res_preview.findings, (LC.ROLLUP_REFUSED_ALREADY_TERMINAL,))
        self.assertIn("already terminal", res_preview.message)
        j2 = LC.read_finalize_journal(self.root, "orc000")
        self.assertIsNotNone(j2)
        self.assertEqual(j2["phase"], LC.PHASE_COMMITTED_INCOMPLETE)

        res_apply = self.retire(orch_exec, "cictl", apply=True)
        self.assertEqual(res_apply.exit_code, LC.EXIT_FINDINGS)
        self.assertEqual(res_apply.findings, (LC.ROLLUP_REFUSED_ALREADY_TERMINAL,))
        self.assertIn("already terminal", res_apply.message)
        j3 = LC.read_finalize_journal(self.root, "orc000")
        self.assertIsNotNone(j3)
        self.assertEqual(j3["phase"], LC.PHASE_COMMITTED_INCOMPLETE)

    def test_transaction_journal_lifecycle_and_fault_recovery(self):
        from unittest import mock
        from agent_workflows import ipd_lifecycle as LC

        # Journal written and cleared
        orch = self.make_set("journal", [("aaa111", 1, "executed", "executed")])
        seen: list[str] = []
        real = LC._write_finalize_journal

        def spy(repo_root, journal):
            seen.append(journal.get("phase", "?"))
            return real(repo_root, journal)

        with mock.patch.object(LC, "_write_finalize_journal", spy):
            res = self.retire(orch, "journal", apply=True)
        self.assertEqual(res.exit_code, 0, res.message)
        for phase in (
            LC.PHASE_PREPARED,
            LC.PHASE_MUTATING,
            LC.PHASE_READY_TO_COMMIT,
            LC.PHASE_COMMITTED_INCOMPLETE,
            LC.PHASE_COMPLETE,
        ):
            self.assertIn(phase, seen)
        self.assertFalse(LC.finalize_journal_path(self.root, "orc000").exists())

        # Injected pre-commit fault rolls back
        orch_f = self.make_set("faulty", [("aaa111", 1, "executed", "executed")])
        before = orch_f.read_text(encoding="utf-8")
        head = _git(self.root, "rev-parse", "HEAD").strip()
        status_before = _git(self.root, "status", "--porcelain")
        res_f = self.retire(orch_f, "faulty", apply=True, fault_injection="after_move")
        self.assertEqual(res_f.exit_code, LC.EXIT_CANNOT_RUN, res_f.message)
        self.assertIn("rolled back", res_f.message)
        self.assertTrue(orch_f.is_file())
        self.assertEqual(orch_f.read_text(encoding="utf-8"), before)
        self.assertEqual(_git(self.root, "rev-parse", "HEAD").strip(), head)
        self.assertEqual(_git(self.root, "status", "--porcelain"), status_before)

        # Stale pre-commit journal recovered before fresh attempt
        orch_r = self.make_set("recov", [("aaa111", 1, "executed", "executed")])
        status_before_r = _git(self.root, "status", "--porcelain")
        first = self.retire(
            orch_r, "recov", apply=True, fault_injection="before_commit"
        )
        self.assertEqual(first.exit_code, LC.EXIT_CANNOT_RUN, first.message)
        self.assertTrue(orch_r.is_file())
        self.assertEqual(_git(self.root, "status", "--porcelain"), status_before_r)
        second = self.retire(orch_r, "recov", apply=True)
        self.assertEqual(second.exit_code, LC.EXIT_OK, second.message)
        self.assertTrue(
            (
                self.root
                / ".aw/records/plans/executed/20260906-recov-00-orc000-synthetic.ipd.md"
            ).is_file()
        )


class GateParityBetweenTheTwoPaths(unittest.TestCase):
    """V-02: pin the ACCEPTED COST of shape (b) - two paths can DRIFT.

    The maintainer chose a separate transition over a linter exemption and accepted drift as its known
    risk. This class is what makes that risk DETECTABLE rather than latent. It enumerates the shared
    gates BY NAME rather than by inspecting control flow, because the failure mode being defended
    against is precisely a gate silently missing from one path.

    THE ENUMERATION IS DELIBERATELY LONGER THAN THE OBVIOUS FOUR. An earlier draft listed status
    legality, the plan move, the commit and post-transition lint (plus an index refresh that plan
    `85bek-qan38` removed from both paths, spec `45xew-rij49` AC-26). `finalize` also
    takes an EXCLUSIVE LOCK, writes a two-phase JOURNAL, performs EARLY CRASH RECOVERY and refuses an
    empty actor. A drift test built from the short list would pass while the rollup ran lockless and
    journal-less inside a live runner in a shared checkout.
    """

    #: Every gate that MUST appear in `ROLLUP_SHARED_GATES`, with the `ipd_lifecycle` evidence for why
    #: it is a real gate on the main path. Written out here so this test is readable as the contract.
    _REQUIRED_SHARED = {
        "worker-role-refusal": "begin, finalize, and retire_orchestrator check worker_role_active",
        "plan-holder-refusal": "begin, finalize, and retire_orchestrator check plan_holder",
        "actor-and-message-required": "finalize refuses an empty actor/message",
        "early-crash-recovery": "finalize resumes/rolls back a prior journal first",
        "exclusive-finalize-lock": "acquire_finalize_lock, released in finally",
        "transaction-journal": "PHASE_PREPARED..PHASE_COMPLETE two-phase journal",
        "status-legality": "checkpoint_allows_status('pre-transition', ...)",
        "plan-move": "status_set.apply_status_change moves the plan",
        "path-scoped-lifecycle-commit": "git commit -- <owned_paths>",
        "post-transition-lint": "_complete_after_commit lints post-transition",
        # plan `64yor-yes38` E-06. Listed HERE, in the contract table, for the same reason the lock and the
        # journal are: it is the step whose REFUSAL protects a co-worker's uncommitted bytes, so a
        # change that forced it (or that advanced the ref some other way, making it a no-op) would
        # remove the protection while every other assertion in this file still passed.
        "refusing-fast-forward-reconciliation": (
            "land_worktree_commit runs `git merge --ff-only` as the SINGLE branch advance and "
            "REFUSES rather than clobbering"
        ),
    }

    def test_gate_parity_declarations_and_reasons(self):
        from agent_workflows import ipd_lifecycle as LC

        missing = sorted(set(self._REQUIRED_SHARED) - set(LC.ROLLUP_SHARED_GATES))
        self.assertEqual(
            missing,
            [],
            "the rollup path dropped a gate the main path performs: "
            + "; ".join(f"{g} ({self._REQUIRED_SHARED[g]})" for g in missing),
        )

        for gate in (
            "exclusive-finalize-lock",
            "transaction-journal",
            "early-crash-recovery",
        ):
            self.assertIn(gate, LC.ROLLUP_SHARED_GATES)

        for gate, reason in LC.ROLLUP_OMITTED_GATES.items():
            self.assertTrue(reason.strip(), f"{gate} is omitted with no reason")
            self.assertGreater(
                len(reason), 120, f"{gate}'s reason is too thin to be a reason"
            )

        self.assertEqual(
            set(LC.ROLLUP_OMITTED_GATES),
            {
                "pre-transition-ev-checkpoint",
                "begin-receipt-requirement",
                "scope-delta-reconciliation",
            },
        )
        self.assertEqual(
            set(LC.ROLLUP_SHARED_GATES) & set(LC.ROLLUP_OMITTED_GATES), set()
        )


class TheSharedGatesAreSharedAsCODE(RollupTransitionCase):
    """The two claims `GateParityBetweenTheTwoPaths` could only make about SOURCE TEXT, made by
    DRIVING both paths instead.

    Split from that class because these need the git-backed fixture: proving a gate is shared requires
    RUNNING both transitions, where the declaration tests above only read module constants.
    """

    def _evidenced_child(self, setid: str) -> Path:
        """A committed child plan whose `E-01`/`V-01` are PERFORMED and evidenced.

        The ordinary `make_set` fixture leaves those rows `pending`, deliberately, because the
        ROLLUP's whole point is retiring a plan nobody executed. The main path is the opposite: its
        pre-transition E/V checkpoint refuses such a plan before taking the lock or opening the
        transaction, so a shared-gate count taken against it would be zero for a reason unrelated to
        sharing. Back-filling the rows here is what lets `finalize` run to completion.
        """

        import subprocess

        child = _write_conforming_plan(
            self.root,
            "pending",
            plan_id="bbb222",
            set_id=setid,
            order=1,
            status="approved",
            kind="child",
        )
        text = child.read_text(encoding="utf-8")
        text = (
            text.replace("- [ ] E-01", "- [x] E-01")
            .replace("- Execution state: pending", "- Execution state: performed")
            .replace("- [ ] V-01", "- [x] V-01")
            .replace(
                "- Observed evidence:",
                "- Observed evidence: verified by running the probe; output recorded.",
            )
            .replace("- Result: pending", "- Result: pass")
        )
        child.write_text(text, encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "evidenced child"], cwd=self.root, check=True
        )
        return child

    #: (the shared helper's attribute name on `ipd_lifecycle`, why sharing it matters)
    SHARED_CALLS = (
        (
            "_early_recovery_result",
            "a prior crashed transaction's journal must be resumed or rolled back BEFORE a fresh "
            "attempt, or the new attempt builds on half-mutated state",
        ),
        (
            "acquire_finalize_lock",
            "the rollup runs inside a live runner that may be finalizing a CHILD at the same moment, "
            "in a checkout shared with other agents, so a lockless rollup interleaves with that "
            "child's own transaction",
        ),
        (
            "_finalize_transaction",
            "the plan move, the path-scoped commit and the index refresh all live here; a private "
            "copy in the rollup is the drift this exists to prevent",
        ),
    )

    def test_the_rollup_performs_no_plan_move_or_commit_of_its_own(self):
        """Behavioral: make the SHARED transaction a no-op and the plan must NOT move.

        REPLACES the `assertNotIn('"commit"', src)` / `assertNotIn("apply_status_change", src)` /
        `assertNotIn("shutil.move", src)` source pin, which could be satisfied by spelling a private
        move differently (`os.replace`, `Path.rename`, `git_mv`) and broke on unrelated edits.

        THE INSTRUMENT IS A NEUTRALIZED `_finalize_transaction`: if the rollup delegates, stubbing it
        out means NOTHING happens to the plan or to HEAD. If the rollup has a private copy of the
        move or the commit, the plan moves (or HEAD advances) anyway, which is the drift.
        """

        from unittest import mock

        from agent_workflows import ipd_lifecycle as LC

        orch = self.make_set("nomove", [("aaa111", 1, "executed", "executed")])
        before = orch.read_text(encoding="utf-8")
        head = _git(self.root, "rev-parse", "HEAD").strip()
        dest = (
            self.root
            / ".aw/records/plans/executed/20260906-nomove-00-orc000-synthetic.ipd.md"
        )

        class _Neutralized:
            ok = False
            exit_code = LC.EXIT_CANNOT_RUN
            message = "neutralized transaction: performed nothing"
            commit = None
            findings: tuple = ()

        with mock.patch.object(
            LC, "_finalize_transaction", return_value=_Neutralized()
        ):
            self.retire(orch, "nomove", apply=True)

        problems = []
        if not orch.is_file():
            problems.append(
                "the plan LEFT `pending/` even though the shared transaction did nothing"
            )
        elif orch.read_text(encoding="utf-8") != before:
            problems.append(
                "the plan's BYTES changed even though the shared transaction did nothing"
            )
        if dest.exists():
            problems.append("the plan APPEARED at its executed/ path")
        if _git(self.root, "rev-parse", "HEAD").strip() != head:
            problems.append(
                "HEAD ADVANCED even though the shared transaction did nothing"
            )
        self.assertEqual(problems, [])


class TheRejectedShapeWasNotTaken(unittest.TestCase):
    """The linter learned NO orchestrator exception, demonstrated BY LINTING orchestrators.

    TWO SOURCE-TEXT PINS WERE DELETED HERE AND ONE BEHAVIORAL TEST ABSORBED THEM.
    `test_the_honesty_checker_has_no_orchestrator_concept` asserted
    `ipd_lint.py`'s text contained the word "orchestrator" ZERO times, and
    `test_the_lint_module_is_not_in_this_plans_scope_paths` asserted the string `ipd_lint` was absent
    from one plan's `- Scope-Paths:` line. Both were change detectors with the same two defects: the
    first breaks if anyone so much as writes the word in a comment (and is satisfied by DELETING such
    a comment while adding a `kind == "orchestrator"` branch spelled through a variable), and the
    second asserts a historical plan's front matter rather than any behavior of the shipped code. A
    plan's scope declaration is enforced by the runner's own scope gate, not by this suite.

    WHAT REPLACES THEM IS THE CLAIM ITSELF, driven: the pre-transition E/V checkpoint must produce the
    SAME findings for an orchestrator as for a child, so the table below lints one document twice with
    only `- Kind:` changed and requires the findings to be IDENTICAL. That is what "no Kind-aware
    exception" means operationally, and unlike a word count it cannot be satisfied by an edit to prose.

    WHY THE SHAPE WAS REJECTED, so the test is not mistaken for pedantry: the maintainer refused a
    linter exemption (spec `95mon-hep29` OQ-1 shape (a)) because a safety check that learns one narrow
    exception is how it quietly stops protecting anything. The exemption lives in the RUNNER-owned
    transition instead, where it is gated on an on-disk eligibility verdict.
    """

    #: (case, the `- Kind:` value, why this row exists)
    KINDS = (
        (
            "an ORCHESTRATOR with an unperformed E-01",
            "orchestrator",
            "THE ROW THE REJECTED SHAPE WOULD HAVE EXEMPTED. If the linter grew a Kind-aware "
            "exception, this is the document that would stop being flagged, and every orchestrator "
            "could then reach `executed` through the ORDINARY human-facing finalize with no evidence",
        ),
        (
            "a CHILD with an identical unperformed E-01",
            "child",
            "THE CONTROL. It fixes what the orchestrator row is compared against, so the assertion "
            "can be 'the findings are the SAME' rather than 'some finding appeared', which a "
            "half-exemption could still satisfy",
        ),
        (
            "a plan with NO `- Kind:` bullet at all",
            None,
            "the legacy shape (74 plans in this repo carry `Order: 0` and no `Kind:`), so a "
            "Kind-dispatching linter cannot take a third path for an absent value either",
        ),
    )

    def test_the_pre_transition_ev_requirement_is_identical_for_every_kind(self):
        from agent_workflows import ipd_lint as L

        body = (
            "## Detailed Implementation Checklist (TODO)\n\n"
            "- [ ] E-01 do a thing.\n"
            "  - Depends on: none\n"
            "  - Expected outcome: x\n"
            "  - Execution state: pending\n"
        )
        results = {}
        wrong = []
        for case, kind, why in self.KINDS:
            text = _plan_text(
                plan_id="orc000",
                set_id="s",
                order=0,
                status="approved",
                kind=kind,
                body=body,
            )
            diags = L.check_checkpoint(L.parse(text), "pre-transition", "pending")
            messages = sorted(d.message for d in diags)
            results[case] = messages
            if not any("E-01" in m and "performed" in m for m in messages):
                wrong.append(
                    f"  {case}:\n"
                    "    - the unperformed E-01 was NOT flagged, so this plan could reach `executed` "
                    f"through the ordinary finalize with no evidence. Findings: {messages!r}\n"
                    f"    this row exists because: {why}"
                )
        self.assertEqual(
            wrong,
            [],
            f"the pre-transition E/V checkpoint exempted {len(wrong)} of {len(self.KINDS)} plan "
            "kinds. FIX: the checkpoint must be UNCONDITIONAL. The maintainer rejected a linter "
            "exemption (spec `95mon-hep29` OQ-1 shape (a)) because a safety check that learns one narrow "
            "exception stops protecting anything; the orchestrator carve-out belongs in the "
            "runner-owned transition, which is gated on an on-disk eligibility verdict, and NOT "
            f"here.\n" + "\n".join(wrong),
        )
        # AND THE FINDINGS MUST BE THE SAME SET, not merely all non-empty: a linter that flagged the
        # orchestrator differently (say, advisory rather than blocking, or with a Kind-specific
        # message) would satisfy every row above while having grown exactly the Kind awareness this
        # test exists to forbid.
        distinct = {tuple(v) for v in results.values()}
        self.assertEqual(
            len(distinct),
            1,
            "the checkpoint produced DIFFERENT findings for different `- Kind:` values, so the "
            "honesty checker has become Kind-aware. The same document with only `- Kind:` changed "
            f"must lint identically. Observed: {results!r}",
        )


# ==================================================================================================
# orchretire Order 03 (`74son-qip74`): WIRING BOTH HOSTS' DISPATCH
#
# WHAT THIS THIRD SECTION PINS, and why it is the half that makes the previous two REACHABLE. Children
# 01 and 02 built a predicate and a transition that NOTHING CALLED: a correct mechanism that no real run
# can reach is indistinguishable, from the outside, from the broken one it replaced. So the tests below
# drive `run_queue` itself rather than the helpers, because the defect was never in a helper:
#
#   * the oc branch wrote a TERMINAL `dependency-blocked` on ANY failure, so an orchestrator whose
#     children finished LATER IN THE SAME RUN was excluded forever, from an event named
#     `orchestrator-deferred`;
#   * one `else` covered two unrelated failures, so `44kix-taj65`'s "leave it queued" fix was right for one
#     and would have SPUN on the other; and
#   * the agy runner had NO `orchestrate` action and no branch reading one, so `aw agy run` would have
#     spent an agent turn AUTHORING against a plan whose purpose the runner supersedes.
#
# EVERY TEST HERE RUNS ON BOTH HOSTS where the behavior is shared, because a one-host fix passes every
# oc-only test - the exact failure `46fix-faq80` recorded when a guard written for one runner let the other
# re-fork four symbols and DRIFT one of them.
#
# THE SPIN TESTS ARE NOT DEFENSIVE PADDING. `test_a_child_only_on_disk_terminates_instead_of_spinning`
# pins a loop that was MEASURED, not imagined: with the naive "reconsider unless a child is dead" rule,
# a scripted run dispatched the orchestrator 201 times without terminating, and the existing drain path
# could not catch it because the drain is reached only when NOTHING is selectable while that
# orchestrator stayed selectable forever.
# ==================================================================================================


def _dispatch_hosts():
    """(label, module) for every host that must behave identically. Both, always."""

    from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd

    return (("oc_runipd", oc_runipd), ("agy_runipd", agy_runipd))


class TheActionDecisionIsSHAREDCode(unittest.TestCase):
    """E-04/V-04: both hosts must call the SAME decider object, not merely agree today.

    Object identity rather than equal outputs, and the distinction is the whole point: two copies agree
    until one is edited, which is precisely how `Heartbeat` DRIFTED after `render_stream` was extracted
    with a one-sided guard. Equal outputs would pass against two copies.

    THIS CLASS PROVES THE DECISION ONLY. The dispatched OUTCOME is `TheAgyHostActsOnTheDecision`'s, and
    reading this class as evidence of host parity is the specific mistake `74son-qip74`'s gate warns about:
    before that class existed, agy DECIDED `orchestrate` and then ignored it.
    """

    def test_action_decision_shared_code_binding_and_queue_derivation(self):
        from agent_workflows import runner_shared

        # 1. Identity
        for name in ("action_for", "determine_action", "dispatch_orchestrator_item"):
            objs = {label: getattr(mod, name) for label, mod in _dispatch_hosts()}
            with self.subTest(symbol=name):
                self.assertIs(
                    objs["oc_runipd"],
                    objs["agy_runipd"],
                    f"{name} must be ONE shared object, not a copy per host",
                )
                self.assertIs(
                    objs["oc_runipd"],
                    getattr(runner_shared, name),
                    f"{name} must be owned by runner_shared",
                )

        # 2. Approved orchestrator is orchestrate on both hosts
        for label, mod in _dispatch_hosts():
            with self.subTest(host=label):
                self.assertEqual(
                    mod.action_for("orchestrator", "approved"), "orchestrate"
                )
                self.assertEqual(
                    mod.action_for("orchestrator", "auto-approved"), "orchestrate"
                )
                self.assertEqual(mod.action_for("orchestrator", "to-review"), "review")
                self.assertEqual(
                    mod.action_for("orchestrator", "draft"), "undetermined"
                )
                self.assertEqual(
                    mod.action_for("orchestrator", "draft", authoring_complete=True),
                    "review",
                )
                self.assertEqual(mod.action_for("child", "approved"), "execute")
                self.assertEqual(mod.action_for(None, "approved"), "execute")

        # 3. Agy queue entry carries kind
        from agent_workflows.runners import agy as agy_runipd

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            RecordBuilder(root).plan(
                title="o",
                slug="o",
                when="2026-09-06",
                id6="orck01",
                plan_role="orchestrator",
                set="kindset",
                order=0,
                status="approved",
            )
            found = agy_runipd.discover_plans(root)
            manifest = agy_runipd.build_dynamic_manifest(root, found)
            entry = manifest["plans"]["orck01"]
            self.assertEqual(entry["kind"], "orchestrator")
            self.assertEqual(
                agy_runipd.action_for(entry["kind"], entry["status"]), "orchestrate"
            )
            self.assertIn("kind", agy_runipd.PlanRecord._fields)

        # 4. Queue build derives orchestrate on both hosts
        import argparse
        import contextlib as _ctx
        import io as _io
        import subprocess

        for label, module in _dispatch_hosts():
            with self.subTest(host_queue=label):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
                    subprocess.run(
                        ["git", "config", "user.email", "t@e.com"], cwd=root, check=True
                    )
                    subprocess.run(
                        ["git", "config", "user.name", "T"], cwd=root, check=True
                    )
                    orc_path = RecordBuilder(root).plan(
                        title="synthetic",
                        slug="synthetic",
                        when="2026-09-06",
                        plan_role="orchestrator",
                        scope_paths="none",
                        priority="medium",
                        work_kind="chore",
                        status="approved",
                        set="qbuild",
                        order=0,
                        highest_e_allocated="01",
                        author="synthetic",
                        id6="orcq01",
                        approval="2026-09-06, synthetic",
                        readiness="go-pending-approval",
                        history=[
                            "- 2026-09-06 approved (synthetic): created.",
                            "- 2026-09-06 /plan-review (synthetic): APPROVE",
                        ],
                        body=(
                            "## Goal\n\nSynthetic goal.\n\n"
                            "## Detailed Implementation Checklist (TODO)\n\n"
                            "- [ ] E-01 CONFIRM chiq01 REACHED executed\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending\n\n"
                            "## Child IPDs, sequence, and dependencies\n\n"
                            "| Order | Id | Status | Plan | Depends on |\n|---|---|---|---|---|\n"
                            "| 01 | chiq01 | executed | .aw/records/plans/executed/20260906-qbuild-01-chiq01-synthetic.ipd.md | none |\n\n"
                            "## Completion criteria (the whole Set is done only when)\n\n- None.\n\n"
                            "## Cross-IPD validation\n\n- None.\n\n"
                            "## Deferred / out of scope (with reason)\n\n- None.\n\n"
                            "## Scope check\n\n- None.\n\n"
                            "## Required tests / validation\n\n- None.\n\n"
                            "## Open questions\n\n- None.\n\n"
                            "## Validation and cross-check (verify before reporting the Set complete)\n\n"
                            "- [ ] V-01 validates E-01\n  - Required evidence: check.\n  - Observed evidence:\n  - Result: pending\n\n"
                            "## Approval and execution gate\n\n- None."
                        ),
                        raw_fields={
                            "Concern": "synthetic.",
                            "Scope": "synthetic.",
                        },
                    )
                    assert isinstance(orc_path, Path)
                    RecordBuilder(root).plan(
                        title="synthetic child",
                        slug="synthetic",
                        when="2026-09-06",
                        plan_role="child",
                        id6="chiq01",
                        set="qbuild",
                        order=1,
                        status="executed",
                        disposition="executed",
                    )
                    from agent_workflows import coverage_record

                    coverage_record.write(
                        orc_path,
                        "pass",
                        model="synthetic",
                        tool="test",
                    )
                    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
                    subprocess.run(["git", "commit", "-qm", "s"], cwd=root, check=True)

                    args = argparse.Namespace(
                        repo=str(root),
                        selectors=["qbuild"],
                        manifest=None,
                        runbook=None,
                        model=None,
                        agent=None,
                        variant=None,
                        opencode="opencode",
                        antigravity="antigravity",
                        full_auto=False,
                        action=None,
                        isolate_worktree=True,
                        validate=None,
                        retry_budget=None,
                        prepare_only=True,
                        profile=None,
                        output_mode=None,
                        new_session=False,
                        verify=False,
                        timeout=None,
                        stall_timeout=None,
                    )
                    buf = _io.StringIO()
                    with _ctx.redirect_stdout(buf), _ctx.redirect_stderr(buf):
                        run_dir = module.initialize_run(args)
                    state = json.loads(
                        (Path(run_dir) / "state.json").read_text(encoding="utf-8")
                    )
                    entry = next(it for it in state["queue"] if it["id6"] == "orcq01")
                    self.assertEqual(entry["action"], "orchestrate")


class DispatchRunCase(unittest.TestCase):
    """Drives a host's real `run_queue` over a synthetic Set, with agent turns stubbed out.

    Stubbing `execute_item` is not a shortcut around the thing under test: the thing under test is
    exactly whether the ORCHESTRATOR path avoids `execute_item` while a CHILD reaches it, so the stub is
    the instrument. It records every call, which is what lets a test assert "no agent turn".
    """

    PLAN = RecordBuilder().plan(
        title="synthetic {kind}",
        when="2026-09-06",
        set="{setid}",
        body="## Child IPDs, sequence, and dependencies\n\n| Order | Id | Child | Depends on |\n|---|---|---|---|\n{rows}",
        raw_fields={
            "Kind": "{kind}",
            "Id": "{id6}",
            "Order": "{order}",
            "Status": "{status}",
        },
        text_only=True,
    )

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.turns: list[str] = []

    def write_plan(self, *, bucket, id6, order, status, kind, setid, declared=()):
        rows = "".join(f"| {tok} | x | x | x |\n" for tok in declared)
        body = (
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Id | Child | Depends on |\n"
            "|---|---|---|---|\n"
            f"{rows}"
        )
        return _write_plan(
            self.root,
            bucket,
            plan_id=id6,
            set_id=setid,
            order=order,
            status=status,
            kind=kind,
            body=body,
        )

    def make_run(self, module, queue, *, run_id="run-dispatch"):
        run_dir = self.root / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        state = {
            "schema_version": 1,
            "run_id": run_id,
            "repo": str(self.root),
            "created_at": "2026-09-06T00:00:00+00:00",
            "updated_at": "2026-09-06T00:00:00+00:00",
            "selectors": ["synthetic"],
            "options": {},
            "set_sessions": {},
            "queue": queue,
        }
        (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
        return run_dir

    def item(self, id6, setid, action, status, *, kind=None, deps=(), position=1):
        return {
            "position": position,
            "id6": id6,
            "setid": setid,
            "action": action,
            "kind": kind or ("orchestrator" if action == "orchestrate" else "child"),
            "status": status,
            "dependencies": list(deps),
            "attempts": [],
        }

    def drive(self, module, run_dir, *, on_turn=None, budget=50):
        """Run the queue with agent turns stubbed, and FAIL LOUDLY on a spin rather than hanging.

        The budget is the spin detector. A test that merely hung would time the suite out with no
        diagnosis; this reports the dispatch count, which is the number that distinguishes 1 from 201.
        """

        import contextlib as _ctx
        import io as _io
        from unittest.mock import patch

        shared = module.dispatch_orchestrator_item
        seen = {"n": 0}

        def counted(*a, **kw):
            seen["n"] += 1
            if seen["n"] > budget:
                raise AssertionError(
                    f"SPIN: the orchestrator was dispatched {seen['n']} times without the run "
                    "terminating; a RECONSIDERED item must become either retired or terminal"
                )
            return shared(*a, **kw)

        def fake_exec(rd, st, it, *a, **kw):
            self.turns.append(str(it.get("id6")))
            if on_turn is not None:
                on_turn(it)
            else:
                it["status"] = "executed"
            module.save_state(rd, st)

        buf = _io.StringIO()
        with patch.object(module, "execute_item", side_effect=fake_exec):
            with patch.object(
                module, "dispatch_orchestrator_item", side_effect=counted
            ):
                with _ctx.redirect_stdout(buf), _ctx.redirect_stderr(buf):
                    rc = module.run_queue(run_dir, retry_incomplete=False)
        self.dispatch_count = seen["n"]
        return rc, json.loads((run_dir / "state.json").read_text())

    def events(self, run_dir):
        path = run_dir / "events.jsonl"
        if not path.exists():
            return []
        return [json.loads(ln) for ln in path.read_text().splitlines() if ln.strip()]

    def statuses(self, state):
        return {it["id6"]: it["status"] for it in state["queue"]}


class AnOrchestratorIsRetiredMidRun(DispatchRunCase):
    """V-01: the case the terminal write made IMPOSSIBLE.

    The orchestrator is offered for dispatch BEFORE its last child finishes, so it must be RECONSIDERED
    and then RE-SELECTED and retired in the SAME run.

    WHERE RECONSIDERATION ACTUALLY HAPPENS, measured rather than assumed, because the plan expected the
    dispatch branch to own it and it does not. `run_queue` has TWO deferral points for an `orchestrate`
    item, and the FIRST one fires:

      1. THE SELECTION GATE (`dependency_status`), which now asks the same shared decision. On
         RECONSIDER it reports UNSATISFIED, so the item is skipped by the inner selection pass and left
         `queued` with no status written, no event, and NO dispatch at all. That is the cheapest correct
         reconsideration and it is the path a mid-run orchestrator takes.
      2. THE DISPATCH BRANCH, reached once the gate admits it, which then retires or terminates it.

    So RE-SELECTION here means "considered again on a later iteration and then dispatched", which is
    asserted below by ITERATION COUNT and final state rather than by a dispatch count of 2: the first
    consideration deliberately never reaches the dispatcher. An item left unlabelled and never
    reconsidered at all would end the run `queued`, and that is the assertion that separates
    reconsidered from forgotten.
    """

    def _set(self, setid="midrun"):
        from agent_workflows import coverage_record as cr

        orc_path = self.write_plan(
            bucket="pending",
            id6="orc100",
            order=0,
            status="approved",
            kind="orchestrator",
            setid=setid,
            declared=("01",),
        )
        cr.write(orc_path, verdict=cr.COVERAGE_PASS, commit=False)
        self.child = self.write_plan(
            bucket="pending",
            id6="chi100",
            order=1,
            status="approved",
            kind="child",
            setid=setid,
        )

    def test_reconsidered_then_retired_in_the_same_run_on_both_hosts(self):
        for label, module in _dispatch_hosts():
            with self.subTest(host=label):
                self.setUp()
                self._set()
                run_dir = self.make_run(
                    module,
                    [
                        # Position 1: the orchestrator is dispatched FIRST, which is what makes this a
                        # test of reconsideration rather than of ordering.
                        self.item(
                            "orc100", "midrun", "orchestrate", "queued", position=1
                        ),
                        self.item("chi100", "midrun", "execute", "queued", position=2),
                    ],
                )

                def finish_child(it):
                    """The child's turn ALSO lands `Status: executed` on disk, as a real turn does."""
                    it["status"] = "executed"
                    self.write_plan(
                        bucket="pending",
                        id6="chi100",
                        order=1,
                        status="executed",
                        kind="child",
                        setid="midrun",
                    )

                from unittest.mock import patch

                # The TRANSITION is stubbed: this test is about the DISPATCH reaching it, and child 02
                # already proves the transition itself against a real git repo. Stubbing keeps this
                # test from silently re-testing `69sir-fof11`.
                from agent_workflows import ipd_lifecycle as LC

                applied = []

                class _Ok:
                    exit_code = 0
                    message = "stubbed retire"

                def fake_retire(repo, plan_path, actor, **kw):
                    applied.append((str(plan_path), kw.get("setid"), actor))
                    return _Ok()

                with patch.object(LC, "retire_orchestrator", side_effect=fake_retire):
                    rc, state = self.drive(module, run_dir, on_turn=finish_child)

                st = self.statuses(state)
                self.assertEqual(
                    st["chi100"], "executed", "the child must have run its turn"
                )
                self.assertEqual(
                    st["orc100"],
                    "executed",
                    "the orchestrator must be RETIRED in this same run, not left blocked",
                )
                # RE-SELECTION, the property that distinguishes RECONSIDERED from FORGOTTEN. The
                # orchestrator was offered at position 1 and DECLINED by the gate on the first
                # iteration (unsatisfied, because its child had not run), then considered again on a
                # later iteration and dispatched. Evidence: the child took its turn FIRST, and the
                # orchestrator still reached the dispatcher afterwards.
                self.assertEqual(
                    self.dispatch_count,
                    1,
                    "the orchestrator must reach the dispatcher EXACTLY once: the first consideration "
                    "is declined by the selection gate (RECONSIDER writes nothing and does not "
                    "dispatch), and re-dispatching it more than once would be a spin",
                )
                self.assertEqual(
                    self.turns,
                    ["chi100"],
                    "only the CHILD may consume an agent turn; the orchestrator must not",
                )
                self.assertTrue(applied, "the retirement transition must be reached")
                # The ORDER is the re-selection proof: the child's turn must precede the retirement, so
                # the orchestrator cannot have been retired on the first consideration.
                names = [e["event"] for e in self.events(run_dir)]
                self.assertIn("orchestrator-finalized", names)
                # And it was NOT terminally labelled on the way, which is the whole defect.
                self.assertEqual(
                    [
                        e
                        for e in self.events(run_dir)
                        if e["event"] == "orchestrator-deferred" and e.get("terminated")
                    ],
                    [],
                    "an orchestrator whose children merely had not finished must never receive a "
                    "TERMINAL disposition; that is the bug this plan fixes",
                )

    def test_an_unfinished_child_yields_RECONSIDER_and_never_a_TERMINAL_disposition(
        self,
    ):
        """The RECONSIDER branch itself, exercised DIRECTLY. SABOTAGE-DRIVEN.

        WHY THE END-TO-END TEST ABOVE CANNOT COVER THIS, discovered by sabotage rather than by reading.
        Forcing the RECONSIDER branch to return TERMINATE left that test PASSING, because
        `dependency_depth` treats every non-orchestrator Set member as a prerequisite of its
        orchestrator, so `queue_sort_key` dispatches the CHILD FIRST no matter what positions the queue
        declares (measured: child depth 0, orchestrator depth 1). By the time the orchestrator is
        dispatched the Set is already complete, so the run never reaches the RECONSIDER branch and a
        broken RECONSIDER is invisible to it.

        That ordering is a FEATURE (it is why a mid-run retirement works at all), so the fix is not to
        fight it but to test the branch on its own. This is the assertion that fails if RECONSIDER is
        ever turned back into a terminal write, which is the exact defect this plan exists to fix.
        """

        self._set("recons")
        decision = rs.decide_orchestrator_dispatch(
            self.root,
            "recons",
            "orc100",
            [
                self.item("orc100", "recons", "orchestrate", "queued"),
                # In the queue and NOT terminal: this run will still act on it.
                self.item("chi100", "recons", "execute", "queued"),
            ],
            terminal_states={"failed-safely", "dependency-blocked", "executed"},
            success_states={"executed"},
        )
        self.assertEqual(
            decision.outcome,
            rs.ORCH_DISPATCH_RECONSIDER,
            "an unfinished child THIS RUN will act on must be RECONSIDERED, never terminal; "
            f"got {decision.outcome!r} ({decision.detail})",
        )
        self.assertNotIn(
            decision.outcome,
            {rs.ORCH_DISPATCH_TERMINATE},
            "the pre-74son-qip74 code wrote a TERMINAL dependency-blocked here",
        )
        self.assertEqual(decision.unfinished, (("chi100", "queued"),))

    def test_the_reconsidered_item_is_left_queued_and_not_relabelled_by_the_cascade(
        self,
    ):
        """The half of RECONSIDER that a status check alone cannot see (F-6).

        `cascade_dependency_blocked` runs at the TOP of every iteration and propagates
        `dependency-blocked` over reverse edges to a fixed point, so it could undo RECONSIDER through a
        path the dispatch never touches. It reads only DECLARED `dependencies` edges, and an
        orchestrator's child-set relationship is not one - asserted here rather than trusted.
        """

        from agent_workflows.runners import oc as oc_runipd

        state = {
            "repo": str(self.root),
            "queue": [
                self.item("orc100", "midrun", "orchestrate", "queued", position=1),
                self.item("chi100", "midrun", "execute", "queued", position=2),
            ],
        }
        self.assertEqual(oc_runipd.cascade_dependency_blocked(state), [])
        self.assertEqual(self.statuses(state)["orc100"], "queued")


class TheSelectionGateUsesTheSameDecision(DispatchRunCase):
    """E-01: the gate is part of the wiring, and missing it left the mechanism UNREACHABLE.

    THE MEASURED DEFECT, which is why this class exists at all. `dependency_status_detailed` has its own
    `action == "orchestrate"` clause and it used the QUEUE-SCOPED `_set_children_all_executed`. Meanwhile
    `initialize_run` derives an already-`executed` child's RUN status as `reviewed` (only
    to-review/draft/approved/auto-approved become `queued`). So for the PRIMARY case spec R-1 names --
    `aw oc run <setid>` on a Set whose children executed in EARLIER runs -- the gate reported
    `satisfied=False, missing=['executed:<child>']` while the on-disk verdict was `eligible=True`, and
    the orchestrator was never selected at all. Wiring only the dispatch branch would have fixed nothing
    for that run, because the dispatch branch was never reached.

    Two predicates answering one question is also how `cascade_dependency_blocked` and this function once
    gave OPPOSITE verdicts (runorder F-7), so the gate now asks the same shared decision.
    """

    def _set(self, setid, child_bucket, child_status):
        self.write_plan(
            bucket="pending",
            id6="orc600",
            order=0,
            status="approved",
            kind="orchestrator",
            setid=setid,
            declared=("01",),
        )
        self.write_plan(
            bucket=child_bucket,
            id6="chi600",
            order=1,
            status=child_status,
            kind="child",
            setid=setid,
        )

    def test_selection_gate_admits_complete_sets_and_blocks_live_children(self):
        from agent_workflows.runners import oc as oc_runipd

        # 1. Complete set is admitted
        self._set("crossrun", "executed", "executed")
        orch = self.item("orc600", "crossrun", "orchestrate", "queued", position=1)
        child = self.item("chi600", "crossrun", "execute", "reviewed", position=2)
        state = {"repo": str(self.root), "queue": [orch, child]}
        satisfied, missing, why = oc_runipd.dependency_status_detailed(orch, state)
        self.assertTrue(satisfied, f"reported missing={missing} reasons={why}")
        self.assertEqual(missing, [])

        # 2. Live child makes orchestrator wait
        self._set("waiting", "pending", "approved")
        orch_wait = self.item("orc600", "waiting", "orchestrate", "queued", position=1)
        child_wait = self.item("chi600", "waiting", "execute", "queued", position=2)
        state_wait = {"repo": str(self.root), "queue": [orch_wait, child_wait]}
        satisfied_wait, missing_wait, why_wait = oc_runipd.dependency_status_detailed(
            orch_wait, state_wait
        )
        self.assertFalse(satisfied_wait, "an unfinished in-queue child must still gate")
        self.assertEqual(missing_wait, ["executed:chi600"])
        self.assertIn("chi600", why_wait["executed:chi600"])
        self.assertIn("queued", why_wait["executed:chi600"])

    def test_the_gate_and_the_dispatch_cannot_disagree(self):
        """The gate and the dispatcher agree on EVERY Set shape, measured by asking both.

        REPLACES A SOURCE-TEXT PIN. This test used to `ast.unparse` the body of
        `dependency_status_detailed` and assert the string `decide_orchestrator_dispatch` appeared in
        it while `_set_children_all_executed` did not. Two defects: it asserted which NAME the gate
        mentions rather than whether the two sites AGREE (a gate could call the shared decision and
        then override its verdict, and the pin would pass), and it breaks on any refactor that moves
        the call behind a helper while changing nothing observable.

        WHAT REPLACES IT ASKS BOTH SITES THE SAME QUESTION over every Set shape that matters and
        requires their verdicts to CORRESPOND: the gate must ADMIT exactly those items the dispatcher
        would RETIRE or TERMINATE, and must WITHHOLD exactly those it would RECONSIDER. That is the
        property the shared decision exists to guarantee, stated directly.

        WHY IT MATTERS, measured (runorder F-7): two predicates answering one question once gave
        OPPOSITE verdicts, and the consequence here is specific. `initialize_run` derives an
        already-`executed` child's RUN status as `reviewed`, so for spec R-1's primary case (a Set
        whose children executed in EARLIER runs) the old queue-scoped gate reported
        `satisfied=False, missing=['executed:<child>']` while the on-disk verdict was `eligible=True`,
        and the orchestrator was never selected at all. Wiring only the dispatch branch would have
        fixed nothing, because the dispatch branch was never reached.
        """

        from agent_workflows.runners import oc as oc_runipd

        #: (case, the child's bucket and plan status, the child's QUEUE status or None to leave the
        #:  child out of the queue entirely, why this shape is worth asking twice)
        shapes = (
            (
                "a cross-run complete Set, child already executed on disk",
                "executed",
                "executed",
                "reviewed",
                "THE R-1 PRIMARY CASE. `reviewed` is exactly what `initialize_run` writes for a plan "
                "already executed on disk, and it is the shape where the two sites DID disagree",
            ),
            (
                "the same Set with NO child in the queue at all",
                "executed",
                "executed",
                None,
                "`aw oc run <orchestrator-id6>`. The old check's no-children branch returned "
                "`(False, [])`, and an empty missing list BLOCKS NOTHING, so this shape measured "
                "nothing at all before the fix",
            ),
            (
                "a child this run will still act on",
                "pending",
                "approved",
                "queued",
                "THE GATE MUST NOT BECOME A RUBBER STAMP. Here the dispatcher would RECONSIDER, so "
                "the gate must WITHHOLD; a gate that admitted this would burn a dispatch on every "
                "iteration",
            ),
            (
                "a child that is terminally dead",
                "pending",
                "approved",
                "failed-safely",
                "the dispatcher TERMINATES here, so the gate must ADMIT: withheld, the item falls to "
                "the drain path, which labels it `dependency-blocked` with whatever the gate "
                "reported, and for the empty case that is the `25fuk-xir76` event naming no dependency",
            ),
        )
        wrong = []
        for case, bucket, plan_status, queue_status, why in shapes:
            self.setUp()
            self.write_plan(
                bucket="pending",
                id6="orc900",
                order=0,
                status="approved",
                kind="orchestrator",
                setid="agree",
                declared=("01",),
            )
            self.write_plan(
                bucket=bucket,
                id6="chi900",
                order=1,
                status=plan_status,
                kind="child",
                setid="agree",
            )
            orch = self.item("orc900", "agree", "orchestrate", "queued", position=1)
            queue = [orch]
            if queue_status is not None:
                queue.append(
                    self.item("chi900", "agree", "execute", queue_status, position=2)
                )
            state = {"repo": str(self.root), "queue": queue}
            satisfied, missing, _why = oc_runipd.dependency_status_detailed(orch, state)
            decision = rs.decide_orchestrator_dispatch(
                self.root,
                "agree",
                "orc900",
                queue,
                terminal_states=set(oc_runipd.TERMINAL_STATES),
                success_states=set(oc_runipd.EXECUTION_SUCCESS_STATES),
            )
            # The correspondence: RECONSIDER is the ONLY outcome the gate may withhold for, because
            # it is the only one that will be reconsidered later in this same run.
            should_admit = decision.outcome != rs.ORCH_DISPATCH_RECONSIDER
            problems = []
            if bool(satisfied) is not should_admit:
                problems.append(
                    f"the GATE says satisfied={satisfied!r} (missing={missing!r}) while the "
                    f"DISPATCHER says {decision.outcome!r} ({decision.detail}). The gate must admit "
                    f"exactly what the dispatcher would act on and withhold only RECONSIDER"
                    + (
                        "  <-- WITHHELD a decision the dispatcher would act on, so the specific "
                        "typed reason is LOST to the drain path"
                        if not satisfied
                        else "  <-- ADMITTED an item the dispatcher will only reconsider, so a "
                        "dispatch is burned on every iteration"
                    )
                )
            if satisfied and missing:
                problems.append(
                    f"the gate reported satisfied with a non-empty missing list {missing!r}, which "
                    "no caller can interpret"
                )
            if problems:
                wrong.append(
                    f"  {case}:\n"
                    + "".join(f"    - {p}\n" for p in problems)
                    + f"    this shape is asked twice because: {why}"
                )
        self.assertEqual(
            wrong,
            [],
            f"the selection gate and the dispatcher disagreed on {len(wrong)} of {len(shapes)} Set "
            "shapes. They must consult ONE shared decision, because two predicates answering one "
            "question is how `cascade_dependency_blocked` and this function once gave OPPOSITE "
            "verdicts (runorder F-7). FIX: if the CROSS-RUN rows fail, the gate has gone back to a "
            "QUEUE-SCOPED check, and the consequence is that spec R-1's primary case is unreachable: "
            "the orchestrator is never selected, so the dispatch branch that would retire it never "
            "runs, and no amount of correctness there can help. If the LIVE-CHILD row fails by "
            "admitting, the gate is a rubber stamp and the run re-dispatches an item it cannot yet "
            f"finish.\n" + "\n".join(wrong),
        )


class ADeadSetTerminatesInsteadOfLooping(DispatchRunCase):
    """V-03: a child that can never become `executed` must END the run, with a naming reason."""

    def test_a_terminally_failed_child_terminates_with_a_reason_naming_it(self):
        for label, module in _dispatch_hosts():
            with self.subTest(host=label):
                self.setUp()
                self.write_plan(
                    bucket="pending",
                    id6="orc200",
                    order=0,
                    status="approved",
                    kind="orchestrator",
                    setid="deadset",
                    declared=("01",),
                )
                self.write_plan(
                    bucket="pending",
                    id6="chi200",
                    order=1,
                    status="approved",
                    kind="child",
                    setid="deadset",
                )
                run_dir = self.make_run(
                    module,
                    [
                        self.item(
                            "orc200", "deadset", "orchestrate", "queued", position=1
                        ),
                        # Already dead: this run cannot make it `executed`.
                        self.item(
                            "chi200", "deadset", "execute", "failed-safely", position=2
                        ),
                    ],
                )
                rc, state = self.drive(module, run_dir)

                self.assertIn(
                    self.statuses(state)["orc200"],
                    rs_terminal(module),
                    "a dead Set's orchestrator must be TERMINAL, not left reconsiderable forever",
                )
                self.assertEqual(self.turns, [], "no agent turn may be spent")
                deferred = [
                    e
                    for e in self.events(run_dir)
                    if e["event"] == "orchestrator-deferred"
                ]
                self.assertTrue(deferred, "the refusal must be recorded")
                last = deferred[-1]
                self.assertTrue(last["terminated"])
                self.assertIn(
                    "chi200",
                    last["detail"],
                    f"the reason must NAME the dead child; got {last['detail']!r}",
                )

    def test_a_child_only_on_disk_terminates_instead_of_spinning(self):
        """THE MEASURED SPIN (E-03/OQ-01), pinned so it cannot come back.

        `dependency_status` gates an `orchestrate` item on its IN-QUEUE children, so when every queued
        child is `executed` the orchestrator is SELECTABLE even though a child on disk is unfinished. A
        naive RECONSIDER then re-dispatches it forever, and the drain path never sees it because the
        drain is reached only when nothing is selectable. Measured before the fix: 201 dispatches.
        """

        for label, module in _dispatch_hosts():
            with self.subTest(host=label):
                self.setUp()
                self.write_plan(
                    bucket="pending",
                    id6="orc300",
                    order=0,
                    status="approved",
                    kind="orchestrator",
                    setid="spinset",
                    declared=("01", "02"),
                )
                self.write_plan(
                    bucket="executed",
                    id6="chia03",
                    order=1,
                    status="executed",
                    kind="child",
                    setid="spinset",
                )
                # Unfinished ON DISK and absent from the queue: nothing this run does can finish it.
                self.write_plan(
                    bucket="pending",
                    id6="chib03",
                    order=2,
                    status="approved",
                    kind="child",
                    setid="spinset",
                )
                run_dir = self.make_run(
                    module,
                    [
                        self.item(
                            "orc300", "spinset", "orchestrate", "queued", position=1
                        ),
                        self.item(
                            "chia03", "spinset", "execute", "executed", position=2
                        ),
                    ],
                )
                rc, state = self.drive(module, run_dir, budget=25)

                self.assertLessEqual(
                    self.dispatch_count,
                    2,
                    "a decision this run cannot change must be made ONCE, not re-evaluated",
                )
                self.assertIn(self.statuses(state)["orc300"], rs_terminal(module))
                deferred = [
                    e
                    for e in self.events(run_dir)
                    if e["event"] == "orchestrator-deferred"
                ]
                self.assertEqual(
                    deferred[-1]["reason"], rs.ORCH_REASON_CHILDREN_NOT_IN_RUN
                )
                self.assertIn("chib03", deferred[-1]["detail"])


class TheFourRefusalReasonsAreDistinguishable(DispatchRunCase):
    """V-02: spec R-9. Four different facts must not share one message.

    The defect being measured: `25fuk-xir76`'s durable event carried `unfinished_children: []` while the run
    summary read "dependency-blocked (unmet dependencies)", naming no dependency at all - because the
    no-children branch returned `(False, [])` and every cause collapsed into one write.
    """

    def _decide(self, setid):
        return rs.decide_orchestrator_dispatch(
            self.root,
            setid,
            "orc400",
            [],
            terminal_states={"failed-safely", "dependency-blocked", "executed"},
            success_states={"executed"},
        )

    def test_each_cause_yields_a_DISTINCT_reason_and_a_detail_that_substantiates_it(
        self,
    ):
        # 1. no children at all.
        self.write_plan(
            bucket="pending",
            id6="orc400",
            order=0,
            status="approved",
            kind="orchestrator",
            setid="nokids",
            declared=("01",),
        )
        nokids = self._decide("nokids")

        # 2. children exist but are unfinished, and this run will not act on them.
        self.write_plan(
            bucket="pending",
            id6="orc401",
            order=0,
            status="approved",
            kind="orchestrator",
            setid="unfin",
            declared=("01",),
        )
        self.write_plan(
            bucket="pending",
            id6="chi401",
            order=1,
            status="approved",
            kind="child",
            setid="unfin",
        )
        unfin = rs.decide_orchestrator_dispatch(
            self.root,
            "unfin",
            "orc401",
            [],
            terminal_states={"failed-safely"},
            success_states={"executed"},
        )

        # 3. the child table declares a row resolving to no plan (the `rununify` shape).
        self.write_plan(
            bucket="pending",
            id6="orc402",
            order=0,
            status="approved",
            kind="orchestrator",
            setid="unauth",
            declared=("01", "03+"),
        )
        self.write_plan(
            bucket="executed",
            id6="chi402",
            order=1,
            status="executed",
            kind="child",
            setid="unauth",
        )
        unauth = rs.decide_orchestrator_dispatch(
            self.root,
            "unauth",
            "orc402",
            [],
            terminal_states={"failed-safely"},
            success_states={"executed"},
        )

        # 4. the transition refuses. Exercised through the dispatcher, because the rewrite from RETIRE
        #    to TERMINATE happens there and nowhere else.
        from agent_workflows import coverage_record as cr

        orc403_path = self.write_plan(
            bucket="pending",
            id6="orc403",
            order=0,
            status="approved",
            kind="orchestrator",
            setid="refuse",
            declared=("01",),
        )
        cr.write(orc403_path, verdict=cr.COVERAGE_PASS, commit=False)
        self.write_plan(
            bucket="executed",
            id6="chi403",
            order=1,
            status="executed",
            kind="child",
            setid="refuse",
        )
        run_dir = self.root / "run-refuse"
        run_dir.mkdir(parents=True, exist_ok=True)
        item = self.item("orc403", "refuse", "orchestrate", "queued")
        state = {"repo": str(self.root), "run_id": "run-refuse", "queue": [item]}

        from unittest.mock import patch

        from agent_workflows import ipd_lifecycle as LC

        class _No:
            exit_code = 3
            message = "REFUSED: synthetic structural refusal"

        with patch.object(LC, "retire_orchestrator", return_value=_No()):
            refused = rs.dispatch_orchestrator_item(
                self.root,
                run_dir,
                state,
                item,
                actor="aw oc run model=test",
                terminal_states={"failed-safely"},
                success_states={"executed"},
            )

        reasons = {
            "no-children": nokids.reason,
            "unfinished": unfin.reason,
            "unauthored": unauth.reason,
            "finalize-refused": refused.reason,
        }
        self.assertEqual(
            len(set(reasons.values())),
            4,
            f"the four causes must be DISTINGUISHABLE; got {reasons}",
        )
        self.assertEqual(nokids.reason, rs.RETIRE_REFUSED_NO_CHILDREN)
        self.assertEqual(unauth.reason, rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS)
        self.assertEqual(refused.reason, rs.ORCH_REASON_FINALIZE_REFUSED)

        # `finalize-refused` is TERMINATE, never RECONSIDER: `60vaf-qeb84` proves a refusal can be
        # structural, and retrying it every iteration would spin.
        self.assertEqual(refused.outcome, rs.ORCH_DISPATCH_TERMINATE)

        # Every detail SUBSTANTIATES its reason, so no summary can claim a cause it cannot name.
        self.assertIn("chi401", unfin.detail)
        self.assertIn("03+", unauth.detail)
        self.assertIn("synthetic structural refusal", refused.detail)
        for label, decision in reasons.items():
            with self.subTest(cause=label):
                self.assertTrue(decision, "every refusal must carry a typed reason")

        # Dispatched item carries typed reason and never claims unnameable dependencies
        run_dir_no = self.root / "run-nokids"
        run_dir_no.mkdir(parents=True, exist_ok=True)
        item_no = self.item("orc400", "nokids", "orchestrate", "queued")
        state_no = {"repo": str(self.root), "run_id": "run-nokids", "queue": [item_no]}
        rs.dispatch_orchestrator_item(
            self.root,
            run_dir_no,
            state_no,
            item_no,
            actor="aw oc run model=test",
            terminal_states={"failed-safely"},
            success_states={"executed"},
        )
        self.assertEqual(item_no["unsatisfied_dependencies"], [])
        self.assertEqual(
            item_no["orchestrator_refusal_reason"], rs.RETIRE_REFUSED_NO_CHILDREN
        )
        self.assertIn("nokids", item_no["orchestrator_refusal_detail"])


class TheAgyHostActsOnTheDecision(DispatchRunCase):
    """V-07: agy must DISPATCH the outcome, which sharing the DECIDER does not accomplish.

    THE CONTRAST THIS CLASS EXISTS FOR. Before it, `agy_runipd` contained the token `orchestrate`
    nowhere outside an unrelated import, derived only `is_review` in `execute_item`, and called
    `execute_item` unconditionally. So a shared decider alone would have shipped a value agy IGNORED,
    while `TheActionDecisionIsSHAREDCode`'s identity assertion still passed. That is why the two are
    separate test classes and why V-04 must not be read as evidence for this.
    """

    def test_the_orchestrate_branch_SHORT_CIRCUITS_before_execute_item_on_both_hosts(
        self,
    ):
        """The branch must guard `execute_item`, measured by making `execute_item` EXPLODE.

        REPLACES AN AST SOURCE SCAN. This test used to parse `agy_runipd`, find `run_queue`, look for
        an `ast.If` whose test mentioned the string `orchestrate`, and assert that some `ast.Continue`
        existed somewhere inside it and that the unparsed branch contained
        `dispatch_orchestrator_item`. Three defects: a branch written as a dict dispatch, an early
        `return`, a guard clause at the top of the loop, or a match statement all short-circuit
        correctly while matching none of those shapes; the `Continue` could belong to an unrelated
        nested branch; and the scan asserted nothing about whether control ACTUALLY avoided
        `execute_item`.

        WHAT REPLACES IT IS THE CONSEQUENCE ITSELF, on BOTH hosts. `execute_item` is patched to RAISE,
        so if control ever reaches it the test fails with that exception rather than with a claim about
        syntax. An agent turn is the thing being prevented (it costs money and authors against a plan
        whose purpose the runner supersedes), so the assertion is that the turn never happens while the
        orchestrator still reaches its terminal state.

        WHY IT RUNS ON BOTH HOSTS: the defect this Set fixed was one-sided. `agy_runipd` contained the
        token `orchestrate` nowhere outside an unrelated import, derived only `is_review` in
        `execute_item`, and called `execute_item` unconditionally, so a shared decider alone would have
        shipped a value agy IGNORED while the identity assertions all passed.
        """

        import contextlib as _ctx
        import io as _io
        from unittest.mock import patch

        from agent_workflows import ipd_lifecycle as LC
        from agent_workflows import runner_shared

        wrong = []
        for label, module in _dispatch_hosts():
            self.setUp()
            # V-04's identity assertion still holds by construction: the decider is untouched.
            if module.action_for is not runner_shared.action_for:
                wrong.append(
                    f"  {label}: does not bind the shared `action_for` at all, so this test cannot "
                    "distinguish a missing BRANCH from a missing DECIDER"
                )
                continue
            from agent_workflows import coverage_record as cr

            orc800_path = self.write_plan(
                bucket="pending",
                id6="orc800",
                order=0,
                status="approved",
                kind="orchestrator",
                setid="branch",
                declared=("01",),
            )
            cr.write(orc800_path, verdict=cr.COVERAGE_PASS, commit=False)
            self.write_plan(
                bucket="executed",
                id6="chi800",
                order=1,
                status="executed",
                kind="child",
                setid="branch",
            )
            run_dir = self.make_run(
                module,
                [self.item("orc800", "branch", "orchestrate", "queued", position=1)],
            )

            class _Ok:
                exit_code = 0
                message = "stubbed retire"

            def exploding_execute(*a, **kw):
                raise AssertionError(
                    "execute_item WAS REACHED for an `orchestrate` item: the branch does not "
                    "short-circuit, so this host spends an AGENT TURN authoring against an "
                    "orchestrator"
                )

            buf = _io.StringIO()
            reached = None
            with patch.object(LC, "retire_orchestrator", return_value=_Ok()):
                with patch.object(
                    module, "execute_item", side_effect=exploding_execute
                ):
                    with _ctx.redirect_stdout(buf), _ctx.redirect_stderr(buf):
                        try:
                            module.run_queue(run_dir, retry_incomplete=False)
                        except AssertionError as exc:
                            reached = str(exc)
            problems = []
            if reached is not None:
                problems.append(reached)
            else:
                state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
                status = self.statuses(state)["orc800"]
                if status != "executed":
                    problems.append(
                        f"the orchestrator ended `{status}` rather than `executed`, so the branch "
                        "avoided `execute_item` but did not reach the retirement either: the item is "
                        "simply dropped"
                    )
                events = [e["event"] for e in self.events(run_dir)]
                if "orchestrator-finalized" not in events:
                    problems.append(
                        f"no `orchestrator-finalized` event was recorded, so the run leaves no "
                        f"durable trace of the retirement; events seen: {events!r}"
                    )
                # No session or prompt artifact either: an agent turn leaves traces even when
                # `execute_item` is stubbed, so both are checked.
                for sub in ("sessions", "prompts"):
                    leftovers = (
                        [p.name for p in (run_dir / sub).glob("*")]
                        if (run_dir / sub).is_dir()
                        else []
                    )
                    if leftovers:
                        problems.append(
                            f"an orchestrator left {sub}/ artifacts {leftovers!r}, which only an "
                            "agent turn produces"
                        )
            if problems:
                wrong.append(
                    f"  {label}:\n" + "".join(f"    - {p}\n" for p in problems)
                )
        self.assertEqual(
            wrong,
            [],
            f"{len(wrong)} of 2 hosts mishandled an `orchestrate` queue item. FIX: the branch must "
            "short-circuit BEFORE `execute_item` and route to the shared performer. Reaching "
            "`execute_item` is the measured defect (`agy_runipd` called it unconditionally and would "
            "have spent an agent turn authoring against an orchestrator); ending in a non-terminal "
            "state instead is the opposite failure, where the branch swallows the item and the "
            f"orchestrator is never retired at all.\n" + "\n".join(wrong),
        )

    def test_neither_host_forks_the_dispatch_or_the_decision(self):
        """Both hosts route an `orchestrate` item through the SHARED performer, proven by patching it.

        REPLACES AN AST SOURCE SCAN that asserted `dispatch_orchestrator_item` and
        `decide_orchestrator_dispatch` were not top-level `def`s in either host module. It was also a
        near-duplicate of the scan in `TheActionDecisionIsSHAREDCode`, so one re-fork failed twice
        while a fork spelled any other way failed neither.

        WHAT REPLACES IT DRIVES `run_queue` ON BOTH HOSTS with the shared performer patched to a spy.
        The spy records the call and returns a TERMINATE decision, so the run ends; the assertion is
        that the spy was reached at all. A host with a private copy of the outcome logic dispatches
        its own way and never touches the spy, which is the drift spec R-10 forbids, and no renaming
        or reformatting can produce a false failure.
        """

        wrong = []
        for label, module in _dispatch_hosts():
            self.setUp()
            self.write_plan(
                bucket="pending",
                id6="orc700",
                order=0,
                status="approved",
                kind="orchestrator",
                setid="forkset",
                declared=("01",),
            )
            self.write_plan(
                bucket="executed",
                id6="chi700",
                order=1,
                status="executed",
                kind="child",
                setid="forkset",
            )
            run_dir = self.make_run(
                module,
                [self.item("orc700", "forkset", "orchestrate", "queued", position=1)],
            )
            calls = []

            def spy(repo, rd, st, it, **kw):
                calls.append(str(it.get("id6")))
                it["status"] = "dependency-blocked"
                module.save_state(rd, st)
                return rs.OrchestratorDispatch(
                    outcome=rs.ORCH_DISPATCH_TERMINATE,
                    reason=rs.ORCH_REASON_NO_CHILDREN,
                    detail="spy",
                )

            import contextlib as _ctx
            import io as _io
            from unittest.mock import patch

            buf = _io.StringIO()
            with patch.object(module, "dispatch_orchestrator_item", side_effect=spy):
                with patch.object(
                    module, "execute_item", side_effect=lambda *a, **k: None
                ):
                    with _ctx.redirect_stdout(buf), _ctx.redirect_stderr(buf):
                        module.run_queue(run_dir, retry_incomplete=False)
            if not calls:
                wrong.append(
                    f"  {label}:\n"
                    "    - the SHARED `dispatch_orchestrator_item` was never called, so this host "
                    "performs the orchestrator outcome with its own code. A private copy agrees until "
                    "one side is edited, and it is invisible to every test written against the "
                    "other host\n"
                    "    this row exists because: spec R-10 requires shared CODE, not two copies; the "
                    "re-fork would be silent until it drifted"
                )
        self.assertEqual(
            wrong,
            [],
            f"{len(wrong)} of 2 hosts do not route an `orchestrate` item through the shared performer. "
            "FIX: import it rather than reimplementing it. `46fix-faq80` recorded exactly this failure "
            "shape, where a guard written for one runner let the other re-fork four symbols and DRIFT "
            f"one of them.\n" + "\n".join(wrong),
        )


def rs_terminal(module):
    """The host's own terminal-state set, read from the host rather than re-listed here."""
    return set(module.TERMINAL_STATES)


# ==================================================================================================
# THE COORDINATOR-OWNED WORKTREE AND THE REFUSING FAST-FORWARD (plan `64yor-yes38`)
# ==================================================================================================


# `_executable_source` AND `_git_arg_lists` WERE DELETED HERE. Both existed only to make
# source-text assertions survivable: the first stripped comments and docstrings so a "does not call
# X" check would not trip over a function that deliberately NAMES the operation it must never
# perform, and the second read the literal leading arguments of every `_git(...)` call so a check
# could say "runs no `git reset`" without matching the word in a message. Their two consumers are
# now behavioral (see `TheSharedGatesAreSharedAsCODE` and
# `test_the_ff_only_merge_is_the_ONLY_command_that_touches_the_shared_tree`, which RECORDS the git
# commands actually executed and the directory each ran in), so the helpers have no callers. Keeping
# them would invite the next source pin.


class TheSharedCheckoutIsNotWhereTheMutationHappens(RollupTransitionCase):
    """E-05/V-05: MEASURE the shared checkout at each observable instant of a SUCCESSFUL retirement.

    WHY NOT FAULT INJECTION, which the plan originally prescribed and which cannot work. Injecting a
    fault RAISES `_InjectedFault` and ABORTS the transaction, so by construction it can only ever
    observe a FAILED retirement. These tests use a real observation SEAM instead, which needs no
    production change: patch a function the transaction calls at the instant of interest and delegate
    to the real one.

    THE ASSERTION IS A COMPARISON, NOT A CLAIM OF CLEANLINESS. The pre-change baseline, measured at
    HEAD `73e284a6` by patching the then-existing post-move plans-index refresh (post-move) and
    `commit_lock.commit_isolated` (pre-commit), was:

        post-move:   RM .aw/records/plans/pending/<plan> -> .aw/records/plans/executed/<plan>
                      M peer.txt
        pre-commit:  R  .aw/records/plans/pending/<plan> -> .aw/records/plans/executed/<plan>
                      M peer.txt
                     ?? .aw/records/plans/INDEX.json
                     ?? .aw/records/plans/INDEX.md

    THE INSTANTS MOVE, WHICH IS WHY THEY ARE NAMED EXPLICITLY. Both original patch points are changed
    by this plan: the index refresh relocated to AFTER the reconciliation (so it is no longer the
    post-move instant) and `commit_isolated` is no longer the call that commits this transaction. The
    counterpart instants in the new sequence are:

    * POST-MOVE  -> the moment `land_worktree_commit` is entered, i.e. after the status edit, the plan
      move AND the commit have all happened in the coordinator worktree and immediately BEFORE the
      shared checkout is touched at all. It is the strictly LATER counterpart of the old post-move
      sample, so anything the old sample showed must be absent here a fortiori.
    * PRE-COMMIT -> the same instant, for the same reason: the commit no longer happens in a second
      step against the shared tree, so "immediately before the commit" and "immediately before the
      shared tree is written" are now the same point. Asserted as a separate sample anyway, taken
      inside the coordinator worktree's `git commit`, so a future change that reintroduces a
      shared-tree commit step is caught.

    THE RESIDUE THAT REMAINS, enumerated rather than left to be inferred: the peer's own unrelated
    dirty file (never ours to touch), and nothing else. The two `?? INDEX.json`/`INDEX.md` lines of
    the old baseline are gone too: since plan `85bek-qan38` finalize regenerates no INDEX file at all
    (spec `45xew-rij49` 4.5 and AC-26), so the shared tree holds no manifest residue after the transaction.
    What must NOT appear at either instant is a staged rename of the plan or the plan present at its
    `executed/` path in the shared tree.
    """

    def _retire_with_samples(self, setid: str):
        """Retire, sampling `git status --porcelain` in the SHARED tree at both instants."""

        from unittest import mock

        from agent_workflows import ipd_lifecycle as LC

        orch = self.make_set(setid, [("aaa111", 1, "executed", "executed")])
        # A peer's unrelated uncommitted edit, so a sample can distinguish plan dirt from peer dirt.
        (self.root / "peer.txt").write_text("peer v1\n", encoding="utf-8")
        _git(self.root, "add", "peer.txt")
        import subprocess

        subprocess.run(
            ["git", "commit", "-q", "-m", "peer base"], cwd=self.root, check=True
        )
        (self.root / "peer.txt").write_text("peer v2 UNCOMMITTED\n", encoding="utf-8")

        samples: dict[str, str] = {}
        real_land = LC.land_worktree_commit
        real_git = LC._git

        def spy_land(repo_root, landed, *, expected_base=None):
            samples["pre-shared-write"] = _git(repo_root, "status", "--porcelain")
            return real_land(repo_root, landed, expected_base=expected_base)

        def spy_git(root, args):
            # The commit inside the coordinator worktree: sample the SHARED tree at that instant.
            if (
                args
                and args[0] == "commit"
                and Path(root).resolve() != self.root.resolve()
            ):
                samples["pre-commit"] = _git(self.root, "status", "--porcelain")
            return real_git(root, args)

        # NOTE the seam is `ipd_lifecycle._git`, NOT `commit_lock._git`: the commit is no longer made
        # by `commit_isolated`, so patching that module would observe nothing and pass vacuously.
        pre = _git(self.root, "rev-parse", "HEAD").strip()
        with mock.patch.object(LC, "land_worktree_commit", spy_land):
            with mock.patch.object(LC, "_git", spy_git):
                res = self.retire(orch, setid, apply=True)
        return orch, res, samples, pre

    def test_shared_checkout_mutation_isolation_and_commit_landing(self):
        from unittest import mock
        from agent_workflows import commit_lock as CL
        from agent_workflows import ipd_lifecycle as LC

        setid = "isolate"
        orch = self.make_set(setid, [("aaa111", 1, "executed", "executed")])
        (self.root / "peer.txt").write_text("peer v1\n", encoding="utf-8")
        _git(self.root, "add", "peer.txt")
        import subprocess

        subprocess.run(
            ["git", "commit", "-q", "-m", "peer base"], cwd=self.root, check=True
        )
        (self.root / "peer.txt").write_text("peer v2 UNCOMMITTED\n", encoding="utf-8")

        samples: dict[str, str] = {}
        commit_roots: list[str] = []
        real_land = LC.land_worktree_commit
        real_git = LC._git

        def spy_land(repo_root, landed, *, expected_base=None):
            samples["pre-shared-write"] = _git(repo_root, "status", "--porcelain")
            return real_land(repo_root, landed, expected_base=expected_base)

        def spy_git(root, args):
            if (
                args
                and args[0] == "commit"
                and Path(root).resolve() != self.root.resolve()
            ):
                samples["pre-commit"] = _git(self.root, "status", "--porcelain")
                commit_roots.append(str(root))
            return real_git(root, args)

        pre = _git(self.root, "rev-parse", "HEAD").strip()
        with mock.patch.object(LC, "land_worktree_commit", spy_land):
            with mock.patch.object(LC, "_git", spy_git):
                res = self.retire(orch, setid, apply=True)

        self.assertEqual(res.exit_code, LC.EXIT_OK, f"{res.message} {res.findings}")
        self.assertTrue(
            commit_roots, "no git commit was observed in coordinator worktree"
        )
        for root in commit_roots:
            self.assertNotEqual(
                Path(root).resolve(),
                self.root.resolve(),
                "the lifecycle commit ran in the SHARED checkout",
            )
        self.assertNotIn("aw-coordinator-", _git(self.root, "worktree", "list"))
        self.assertNotIn(
            CL.COORDINATOR_WORKTREE_PREFIX, _git(self.root, "branch", "--list", "-a")
        )

        self.assertIn("pre-commit", samples)
        self.assertIn("pre-shared-write", samples)
        for instant, text in samples.items():
            lines = [ln for ln in text.splitlines() if ln.strip()]
            self.assertEqual([ln for ln in lines if ln[:1] == "R"], [])
            self.assertEqual([ln for ln in lines if "/executed/" in ln], [])
            self.assertEqual([ln for ln in lines if "peer.txt" not in ln], [])

        self.assertFalse(orch.exists())
        self.assertTrue(
            (
                self.root
                / f".aw/records/plans/executed/20260906-{setid}-00-orc000-synthetic.ipd.md"
            ).is_file()
        )

        self.assertEqual(
            (self.root / "peer.txt").read_text(encoding="utf-8"),
            "peer v2 UNCOMMITTED\n",
        )

        self.assertEqual(
            _git(self.root, "rev-list", "--count", f"{pre}..HEAD").strip(), "1"
        )
        assert res.commit is not None
        self.assertEqual(_git(self.root, "rev-parse", "HEAD").strip(), res.commit)
        changed = set(
            _git(
                self.root,
                "show",
                "--name-only",
                "--no-renames",
                "--format=",
                res.commit,
            ).split()
        )
        self.assertEqual(
            changed,
            {
                f".aw/records/plans/pending/20260906-{setid}-00-orc000-synthetic.ipd.md",
                f".aw/records/plans/executed/20260906-{setid}-00-orc000-synthetic.ipd.md",
                ".aw/records/meta/orc000.jsonl",
            },
        )


class TheSharedTreeIsReconciledByARefusingFastForward(RollupTransitionCase):
    """E-06/V-06: the three arms of the reconciliation, exercised through the REAL code path.

    Each arm is measured, not asserted from prose, and the arms are distinguished by git's EXIT CODE
    plus the tree state, never by string-matching git's message (the two failure arms word themselves
    differently: `error:` with rc=1 for the would-be-overwritten refusal, `fatal:` with rc=128 for
    divergence).
    """

    def test_the_clean_arm_fast_forwards_and_only_permitted_mutations_touch_shared_tree(
        self,
    ):
        import subprocess
        from unittest import mock
        from agent_workflows import ipd_lifecycle as LC

        orch = self.make_set("ffclean", [("aaa111", 1, "executed", "executed")])
        (self.root / "peer.txt").write_text("peer v1\n", encoding="utf-8")
        _git(self.root, "add", "peer.txt")
        subprocess.run(
            ["git", "commit", "-q", "-m", "peer base"], cwd=self.root, check=True
        )
        (self.root / "peer.txt").write_text("peer v2 UNCOMMITTED\n", encoding="utf-8")

        observed: list[tuple[str, tuple[str, ...]]] = []
        real_git = LC._git

        def recording_git(root, args):
            observed.append((str(Path(root).resolve()), tuple(args)))
            return real_git(root, args)

        seen: dict[str, object] = {}
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            out = real_land(repo_root, landed, expected_base=expected_base)
            seen["landing"] = out
            return out

        with mock.patch.object(LC, "_git", recording_git):
            with mock.patch.object(LC, "land_worktree_commit", spy_land):
                res = self.retire(orch, "ffclean", apply=True)

        self.assertEqual(res.exit_code, LC.EXIT_OK, f"{res.message} {res.findings}")
        landing = seen["landing"]
        self.assertEqual(landing.status, LC.RECONCILED_OK, landing.detail)  # type: ignore[union-attr]
        self.assertEqual(landing.returncode, 0)  # type: ignore[union-attr]
        self.assertIn("Fast-forward", landing.detail)  # type: ignore[union-attr]
        self.assertNotIn("Already up to date", landing.detail)  # type: ignore[union-attr]

        porcelain = [
            ln
            for ln in _git(self.root, "status", "--porcelain").splitlines()
            if ln.strip()
        ]
        self.assertEqual(
            [ln for ln in porcelain if "peer.txt" not in ln and "/INDEX." not in ln],
            [],
            f"the shared checkout holds more than the peer's dirt: {porcelain}",
        )
        self.assertEqual(
            [ln for ln in porcelain if "-orc000-" in ln],
            [],
            f"the plan itself is dirty in the shared checkout after landing: {porcelain}",
        )
        self.assertEqual(
            (self.root / "peer.txt").read_text(encoding="utf-8"),
            "peer v2 UNCOMMITTED\n",
        )
        self.assertTrue(
            (
                self.root
                / ".aw/records/plans/executed/20260906-ffclean-00-orc000-synthetic.ipd.md"
            ).is_file()
        )

        shared = str(self.root.resolve())
        shared_calls = [args for root, args in observed if root == shared]
        self.assertTrue(shared_calls)

        MUTATING = {
            "merge",
            "reset",
            "checkout",
            "restore",
            "clean",
            "stash",
            "update-ref",
            "switch",
            "rebase",
            "cherry-pick",
            "apply",
            "commit",
            "am",
            "pull",
        }
        mutations = [args for args in shared_calls if args and args[0] in MUTATING]
        plan_rel = (
            ".aw/records/plans/pending/20260906-ffclean-00-orc000-synthetic.ipd.md"
        )

        def _permitted(args: tuple[str, ...]) -> bool:
            if args[:2] == ("merge", "--ff-only"):
                return True
            return list(args) == ["checkout", "HEAD", "--", plan_rel]

        problems = []
        for args in mutations:
            if not _permitted(args):
                problems.append(f"`git {' '.join(args)}` mutated the SHARED checkout")
            if args[0] == "merge" and "--ff-only" not in args:
                problems.append("a merge ran WITHOUT `--ff-only`")
            if args[0] == "update-ref":
                problems.append("update-ref ran against shared checkout")
            if args[0] in {"reset", "restore", "clean", "stash", "switch"}:
                problems.append(f"forcing command `git {' '.join(args)}` ran")
        if [tuple(a[:2]) for a in mutations].count(("merge", "--ff-only")) != 1:
            problems.append(
                "the branch must be advanced by EXACTLY ONE `merge --ff-only`"
            )
        self.assertEqual(problems, [])

    def test_the_contended_arm_refuses_and_the_peers_bytes_survive(self):
        """A local modification to the plan being moved: git refuses (rc=1) and nothing is lost."""
        from unittest import mock
        from agent_workflows import ipd_lifecycle as LC

        orch = self.make_set("ffdirty", [("aaa111", 1, "executed", "executed")])
        head = _git(self.root, "rev-parse", "HEAD").strip()
        original = orch.read_text(encoding="utf-8")
        peer_bytes = original + "\nPEER EDIT IN FLIGHT, uncommitted\n"
        real_git = LC._git

        def spy_git(root, args):
            if (
                args
                and args[0] == "commit"
                and Path(root).resolve() != self.root.resolve()
            ):
                orch.write_text(peer_bytes, encoding="utf-8")
            return real_git(root, args)

        seen: dict[str, object] = {}
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            out = real_land(repo_root, landed, expected_base=expected_base)
            seen["landing"] = out
            return out

        with mock.patch.object(LC, "_git", spy_git):
            with mock.patch.object(LC, "land_worktree_commit", spy_land):
                res = self.retire(orch, "ffdirty", apply=True)

        landing = seen["landing"]
        self.assertEqual(landing.status, LC.RECONCILED_REFUSED, landing.detail)  # type: ignore[union-attr]
        self.assertEqual(landing.returncode, 1, landing.detail)  # type: ignore[union-attr]
        self.assertIn(
            ".aw/records/plans/pending/20260906-ffdirty-00-orc000-synthetic.ipd.md",
            landing.paths,  # type: ignore[union-attr]
        )
        self.assertNotEqual(res.exit_code, LC.EXIT_OK, res.message)
        self.assertIn("would be overwritten", res.message)
        self.assertEqual(orch.read_text(encoding="utf-8"), peer_bytes)
        self.assertEqual(_git(self.root, "rev-parse", "HEAD").strip(), head)

    def test_the_contended_arm_clears_journal_and_retry_succeeds(self):
        """E-06: on the contended arm, the journal is cleared and a retry succeeds after the peer lands.

        Why this is a race rather than a steady state: the rollup's up-front guard refuses a dirty
        orchestrator before anything mutates, so reaching the contended merge requires the peer's edit
        to arrive after that check (simulated via the _git seam).
        """
        from unittest import mock
        from agent_workflows import ipd_lifecycle as LC

        orch = self.make_set("ffretry", [("aaa111", 1, "executed", "executed")])
        original = orch.read_text(encoding="utf-8")
        peer_bytes = original + "\nPEER EDIT IN FLIGHT, uncommitted\n"
        real_git = LC._git

        def spy_git(root, args):
            if (
                args
                and args[0] == "commit"
                and Path(root).resolve() != self.root.resolve()
            ):
                orch.write_text(peer_bytes, encoding="utf-8")
            return real_git(root, args)

        with mock.patch.object(LC, "_git", spy_git):
            res1 = self.retire(orch, "ffretry", apply=True)

        self.assertNotEqual(res1.exit_code, LC.EXIT_OK, res1.message)
        # Journal must be cleared rather than PHASE_UNKNOWN_OUTCOME
        orch_id6 = "orc000"
        journal = LC.read_finalize_journal(self.root, orch_id6)
        self.assertIsNone(journal, f"journal must be cleared, got: {journal}")

        # Peer commits their edit; tree becomes clean
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "peer committed orchestrator edit")

        # Retry after peer lands succeeds
        res2 = self.retire(orch, "ffretry", apply=True)
        self.assertEqual(res2.exit_code, LC.EXIT_OK, res2.message)
        exec_path = (
            self.root
            / ".aw/records/plans/executed/20260906-ffretry-00-orc000-synthetic.ipd.md"
        )
        self.assertTrue(
            exec_path.is_file(), "orchestrator must reach executed/ on retry"
        )

    def test_the_diverged_arm_is_a_race_with_its_own_exit_code(self):
        """A peer COMMIT landing mid-transaction: rc=128, no fast-forward exists, tree clean."""
        import subprocess
        from unittest import mock
        from agent_workflows import ipd_lifecycle as LC

        orch = self.make_set("ffrace", [("aaa111", 1, "executed", "executed")])
        real_git = LC._git

        def spy_git(root, args):
            if (
                args
                and args[0] == "commit"
                and Path(root).resolve() != self.root.resolve()
            ):
                (self.root / "peer.txt").write_text("peer landed\n", encoding="utf-8")
                subprocess.run(["git", "add", "peer.txt"], cwd=self.root, check=True)
                subprocess.run(
                    ["git", "commit", "-q", "-m", "peer landed first"],
                    cwd=self.root,
                    check=True,
                )
            return real_git(root, args)

        seen: dict[str, object] = {}
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            out = real_land(repo_root, landed, expected_base=expected_base)
            seen["landing"] = out
            seen["landed"] = landed
            return out

        with mock.patch.object(LC, "_git", spy_git):
            with mock.patch.object(LC, "land_worktree_commit", spy_land):
                res = self.retire(orch, "ffrace", apply=True)

        landing = seen["landing"]
        self.assertEqual(landing.status, LC.RECONCILED_RACED, landing.detail)  # type: ignore[union-attr]
        self.assertEqual(landing.returncode, 128, landing.detail)  # type: ignore[union-attr]
        self.assertIn("DIVERGED", landing.detail)  # type: ignore[union-attr]
        self.assertNotEqual(res.exit_code, LC.EXIT_OK, res.message)
        self.assertEqual(
            _git(self.root, "log", "-1", "--format=%s").strip(), "peer landed first"
        )
        ancestor = subprocess.run(
            ["git", "merge-base", "--is-ancestor", str(seen["landed"]), "HEAD"],
            cwd=self.root,
            capture_output=True,
        )
        self.assertNotEqual(ancestor.returncode, 0)
        self.assertTrue(orch.is_file())


class FinalizeWritesNoPlansIndexAfterTheReconciliation(RollupTransitionCase):
    """Plan `85bek-qan38` (spec `45xew-rij49` 4.5 and AC-26): the transaction regenerates no INDEX file.

    This class used to prove the fail-loud plans-index refresh ran AFTER the reconciliation and raised
    on non-convergence. That refresh is gone: the SQLite metadata cache replaces the INDEX files and
    its freshness rule replaces the refresh. The success-path case is kept and retargeted to the new
    contract: the reconciliation still lands the commit, and no `INDEX.json`/`INDEX.md` appears.
    """

    def test_retirement_reconciles_and_writes_no_plans_index(self):
        from unittest import mock
        from agent_workflows import ipd_lifecycle as LC

        orch = self.make_set("idxorder", [("aaa111", 1, "executed", "executed")])
        plans = self.root / ".aw" / "records" / "plans"
        for name in ("INDEX.json", "INDEX.md"):
            self.assertFalse((plans / name).exists(), f"fixture sanity: {name}")
        order: list[str] = []
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            order.append("reconcile")
            return real_land(repo_root, landed, expected_base=expected_base)

        with mock.patch.object(LC, "land_worktree_commit", spy_land):
            res = self.retire(orch, "idxorder", apply=True)
        self.assertEqual(res.exit_code, 0, res.message)
        self.assertEqual(order, ["reconcile"])
        name = "20260906-idxorder-00-orc000-synthetic.ipd.md"
        self.assertTrue((plans / "executed" / name).is_file())
        self.assertFalse((plans / "pending" / name).exists())
        for idx in ("INDEX.json", "INDEX.md"):
            self.assertFalse((plans / idx).exists(), f"the retirement created {idx}")
        self.assertIsNone(LC.read_finalize_journal(self.root, "orc000"))


class AFailedRetirementCannotDestroyAPeersInFlightEdit(RollupTransitionCase):
    """E-08/V-08: the one requirement here whose failure means DATA LOSS rather than a wrong report.

    `_rollback_precommit` step 2 used to write `journal["original_bytes"]` over `original_path`
    UNCONDITIONALLY. That was correct while this transaction was the party that moved that file away:
    nothing else could legitimately be there. Once the relocation happens in the coordinator worktree
    the shared-tree file is NEVER TOUCHED by the transaction, so the same write becomes an
    unconditional overwrite of whatever a peer has there.

    MEASURED before the guard, with a worktree-shaped journal and a peer edit in flight:
    before `'- Status: approved\\nPEER EDIT IN FLIGHT, uncommitted\\n'`, after
    `'- Status: approved\\nORIGINAL\\n'` -- the peer's bytes destroyed. And because the destructive
    write happens before the later steps, even a rollback that REPORTS FAILURE had already destroyed
    it.
    """

    def _worktree_shaped_journal(self, orch: Path, original: str) -> dict:
        from agent_workflows import ipd_lifecycle as LC

        rel = LC._repo_relative(self.root, orch)
        return {
            "plan_id": "orc000",
            "original_path": rel,
            "original_bytes": original,
            "dest_path": rel.replace("/pending/", "/executed/"),
            "owned_paths": [rel, rel.replace("/pending/", "/executed/")],
            "git_index_entries": {},
            "moved_bytes": original,
            "phase": LC.PHASE_MUTATING,
        }

    def test_rollback_preserves_peer_edits_restores_half_moves_and_is_idempotent(self):
        from unittest import mock
        from agent_workflows import ipd_lifecycle as LC

        # 1. Peer edit at plan's original path is not overwritten
        orch = self.make_set("rbpeer", [("aaa111", 1, "executed", "executed")])
        original = orch.read_text(encoding="utf-8")
        peer_bytes = original + "\nPEER EDIT IN FLIGHT, uncommitted\n"
        orch.write_text(peer_bytes, encoding="utf-8")

        ok, msg = LC._rollback_precommit(
            self.root, self._worktree_shaped_journal(orch, original)
        )
        self.assertEqual(orch.read_text(encoding="utf-8"), peer_bytes)
        self.assertFalse(ok, msg)
        self.assertIn("unknown-outcome", msg)
        self.assertIn(LC._repo_relative(self.root, orch), msg)

        # 2. Genuine half-move is still restored
        orch2 = self.make_set("rbhalf", [("aaa111", 1, "executed", "executed")])
        original2 = orch2.read_text(encoding="utf-8")
        journal2 = self._worktree_shaped_journal(orch2, original2)
        dest2 = self.root / journal2["dest_path"]
        dest2.parent.mkdir(parents=True, exist_ok=True)
        dest2.write_text(original2, encoding="utf-8")
        orch2.unlink()

        ok2, msg2 = LC._rollback_precommit(self.root, journal2)
        self.assertTrue(ok2, msg2)
        self.assertTrue(orch2.is_file(), "an absent origin must be restored")
        self.assertEqual(orch2.read_text(encoding="utf-8"), original2)
        self.assertFalse(dest2.exists(), "the moved destination must be removed")

        # 3. Rollback is idempotent when origin matches
        for attempt in (1, 2):
            with self.subTest(attempt=attempt):
                ok_idem, _msg_idem = LC._rollback_precommit(self.root, journal2)
                self.assertTrue(ok_idem)
                self.assertEqual(orch2.read_text(encoding="utf-8"), original2)

        # 4. End-to-end through real transaction with peer edit
        orch3 = self.make_set("rbreal", [("aaa111", 1, "executed", "executed")])
        original3 = orch3.read_text(encoding="utf-8")
        peer_bytes3 = original3 + "\nPEER EDIT IN FLIGHT, uncommitted\n"
        head = _git(self.root, "rev-parse", "HEAD").strip()
        real_git = LC._git

        def spy_git(root, args):
            if (
                args
                and args[0] == "add"
                and Path(root).resolve() != self.root.resolve()
            ):
                orch3.write_text(peer_bytes3, encoding="utf-8")
            return real_git(root, args)

        with mock.patch.object(LC, "_git", spy_git):
            res = self.retire(
                orch3, "rbreal", apply=True, fault_injection="before_commit"
            )
        self.assertNotEqual(res.exit_code, LC.EXIT_OK, res.message)
        self.assertEqual(
            orch3.read_text(encoding="utf-8"),
            peer_bytes3,
            "a failed retirement destroyed a co-worker's uncommitted bytes",
        )
        self.assertEqual(_git(self.root, "rev-parse", "HEAD").strip(), head)


class AFailedRetirementLeavesTheManifestsAsItFoundThem(RollupTransitionCase):
    """E-01/E-02 of plan `34roz-bib41`: the rollback must not WRITE the plans manifests at all.

    WHY THIS CLASS EXISTS BESIDE THE PORCELAIN ASSERTION in
    `TheSharedGatesActuallyFireOnTheRollupPath`. That assertion is the right one at the right site,
    but it cannot see the whole property, for a reason worth stating: the manifests are GITIGNORED in
    the real repository, so `git status --porcelain` there reports NOTHING whether they were created
    or not. (They show as `??` in this fixture only because its `.gitignore` carries `.aw/state/`
    alone.) An assertion that can be satisfied by a file being invisible rather than absent is not
    the assertion this fix needs, so the EXISTENCE of the files is checked directly here.

    BOTH PRIOR-STATE CASES ARE COVERED, because only one of them was ever broken and a test covering
    only that one would not prove the fix is safe:

    * ABSENT beforehand: the measured defect. Regeneration CREATED both manifests, so a tree that had
      none had two. They must be absent again.
    * PRESENT beforehand: regeneration was already byte-exact here (by the time step 4 ran the corpus
      was restored and the generator is deterministic), so this case guards against the fix
      REGRESSING what the old code got right by accident.
    """

    MANIFESTS = ("INDEX.json", "INDEX.md")

    def _manifest_paths(self):
        base = self.root / ".aw" / "records" / "plans"
        return [base / name for name in self.MANIFESTS]

    def _manifest_state(self):
        """Existence + bytes for both manifests, so ABSENT is distinguishable from PRESENT."""
        return {
            p.name: (p.read_bytes() if p.exists() else None)
            for p in self._manifest_paths()
        }

    def _index_check_rc(self) -> int:
        """Exit code of the plans content drift rules `aw index plans --check` runs (plan `50zav-nuz48`)."""
        import argparse

        from agent_workflows import artifact_core as _core
        from agent_workflows import plans_index as PIDX

        repo_root, plans_dir = PIDX._dirs(argparse.Namespace(dir=str(self.root)))
        return _core.drift_exit_code(PIDX.check_drift(repo_root, plans_dir))

    def _seed_manifests(self) -> None:
        """Write leftover manifests, so the PRESENT-beforehand case has bytes.

        Plan `50zav-nuz48` deleted the plans INDEX writer (spec `45xew-rij49` 4.5), so the bytes are a fixed
        stand-in for a manifest an older `aw index plans` left behind.
        """
        base = self.root / ".aw" / "records" / "plans"
        (base / "INDEX.json").write_text("[]\n", encoding="utf-8")
        (base / "INDEX.md").write_text("<!-- leftover manifest -->\n", encoding="utf-8")

    def test_failed_retirement_preserves_manifest_absence_presence_and_peer_writes(
        self,
    ):
        from unittest import mock
        from agent_workflows import ipd_lifecycle as LC

        # Case 1: ABSENT beforehand -> remains absent (no plans INDEX writer exists, plan `50zav-nuz48`)
        orch = self.make_set("mfabs", [("aaa111", 1, "executed", "executed")])
        for p in self._manifest_paths():
            self.assertFalse(p.exists(), f"fixture sanity: {p.name} must start absent")

        res = self.retire(orch, "mfabs", apply=True, fault_injection="after_move")
        self.assertEqual(res.exit_code, LC.EXIT_CANNOT_RUN, res.message)

        for p in self._manifest_paths():
            self.assertFalse(p.exists(), f"a FAILED retirement CREATED {p.name}")
        self.assertEqual(self._index_check_rc(), 0)

        # Case 2: PRESENT beforehand -> remains byte-identical
        orch2 = self.make_set("mfpres", [("aaa111", 1, "executed", "executed")])
        self._seed_manifests()
        before = self._manifest_state()
        for name, data in before.items():
            self.assertIsNotNone(data, f"fixture sanity: {name} must start present")

        res2 = self.retire(orch2, "mfpres", apply=True, fault_injection="after_move")
        self.assertEqual(res2.exit_code, LC.EXIT_CANNOT_RUN, res2.message)
        self.assertEqual(self._manifest_state(), before)
        # Under spec 45xew-rij49 4.5, leftover INDEX.md is no longer in _EXCLUDE_NAMES; verify
        # zero drift on all actual plan records after rollback.
        import argparse as _ap
        from agent_workflows import plans_index as _PIDX

        repo_r, plans_d = _PIDX._dirs(_ap.Namespace(dir=str(self.root)))
        plan_drift = [
            d for d in _PIDX.check_drift(repo_r, plans_d) if d.location != "INDEX.md"
        ]
        self.assertEqual(plan_drift, [])

        # Case 3: Peer's manifest write inside window is not clobbered
        orch3 = self.make_set("mfpeer", [("aaa111", 1, "executed", "executed")])
        self._seed_manifests()
        target = self.root / ".aw" / "records" / "plans" / "INDEX.json"
        peer_bytes = '{"peer": "wrote this during the window"}\n'
        real = LC._rollback_precommit

        def spy_rb(repo_root, journal):
            target.write_text(peer_bytes, encoding="utf-8")
            return real(repo_root, journal)

        with mock.patch.object(LC, "_rollback_precommit", spy_rb):
            res3 = self.retire(
                orch3, "mfpeer", apply=True, fault_injection="after_move"
            )

        self.assertEqual(res3.exit_code, LC.EXIT_CANNOT_RUN, res3.message)
        self.assertEqual(target.read_text(encoding="utf-8"), peer_bytes)
        self.assertIn("rolled back", res3.message)

    def test_success_path_writes_no_index_and_failure_reporting_invariants(self):
        from unittest import mock
        from agent_workflows import ipd_lifecycle as LC

        # Success path writes no manifests (plan `85bek-qan38`, spec `45xew-rij49` AC-26)
        orch = self.make_set("mfok", [("aaa111", 1, "executed", "executed")])
        for p in self._manifest_paths():
            self.assertFalse(p.exists(), f"fixture sanity: {p.name} must start absent")
        res = self.retire(orch, "mfok", apply=True)
        self.assertEqual(res.exit_code, LC.EXIT_OK, f"{res.message} {res.findings}")
        name = "20260906-mfok-00-orc000-synthetic.ipd.md"
        self.assertTrue(
            (self.root / ".aw" / "records" / "plans" / "executed" / name).is_file()
        )
        for p in self._manifest_paths():
            self.assertFalse(p.exists(), f"a SUCCESSFUL retirement created {p.name}")

        # Real cause failure reports unknown-outcome
        orch2 = self.make_set("mfarm", [("aaa111", 1, "executed", "executed")])
        rel = LC._repo_relative(self.root, orch2)
        dest_rel = rel.replace("/pending/", "/executed/")
        dest = self.root / dest_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text("A CONCURRENT WRITER'S CONTENT\n", encoding="utf-8")
        journal = {
            "plan_id": "orc000",
            "original_path": rel,
            "original_bytes": orch2.read_text(encoding="utf-8"),
            "dest_path": dest_rel,
            "owned_paths": [rel, dest_rel],
            "git_index_entries": {},
            "moved_bytes": "WHAT THIS TRANSACTION WROTE\n",
            "phase": LC.PHASE_MUTATING,
        }
        ok, msg = LC._rollback_precommit(self.root, journal)
        self.assertFalse(ok, msg)
        self.assertIn("unknown-outcome", msg)
        self.assertEqual(
            dest.read_text(encoding="utf-8"),
            "A CONCURRENT WRITER'S CONTENT\n",
        )
        dest.unlink()

        # Invariant check
        self.assertIn(
            "gitignored",
            LC._pre_commit_phase_leaves_manifests_untouched(),
        )

        cases = [
            (fault, present)
            for fault in ("before_mutation", "after_move", "before_commit")
            for present in (False, True)
        ]
        for i, (fault, present) in enumerate(cases):
            with self.subTest(fault=fault, manifests_present=present):
                orch_case = self.make_set(
                    f"inv{i}", [("aaa111", 1, "executed", "executed")]
                )
                if present:
                    self._seed_manifests()
                else:
                    for p in self._manifest_paths():
                        p.unlink(missing_ok=True)
                expected = self._manifest_state()
                self.assertEqual(
                    all(v is not None for v in expected.values()),
                    present,
                )

                seen: dict = {}
                real_rb = LC._rollback_precommit

                def spy_inv(repo_root, j, _real=real_rb, _seen=seen):
                    _seen["at_entry"] = self._manifest_state()
                    return _real(repo_root, j)

                with mock.patch.object(LC, "_rollback_precommit", spy_inv):
                    self.retire(orch_case, f"inv{i}", apply=True, fault_injection=fault)

                self.assertEqual(seen.get("at_entry"), expected)


class OrchestratorRetirementRowAuditAndHonestRecord(RollupTransitionCase):
    """Regression tests for IPD 69mah-cuq26:
    1. An orchestrator with untyped / non-conforming checklist rows is refused at rollup retirement.
    2. A proceeding retirement writes the superseded statement into the body beside the checklist,
       leaving items unchecked, and post-transition lint conforms.
    """

    def test_an_orchestrator_with_untyped_checklist_rows_is_refused_at_retirement(self):
        """E-02 / E-04: An orchestrator with untyped checklist rows (54kig-mav63 / 49rup-kix26 shape) is refused.

        Pins the hole review measured (PR-004): a parent whose children all executed, but whose
        checklist rows are untyped (not conforming to IPD-S407), must not reach executed/ via
        rollup retirement.
        """
        from agent_workflows import ipd_lifecycle as LC

        orch = self.make_set(
            "untyped", [("aaa111", 1, "executed", "executed")], untyped_checklist=True
        )
        # Ensure the orchestrator on disk has an untyped checklist row (e.g. TODO action)
        text = orch.read_text(encoding="utf-8")
        self.assertIn("- [ ] E-01 TODO one observable action.", text)
        res = self.retire(orch, "untyped", apply=True)
        self.assertEqual(res.exit_code, LC.EXIT_FINDINGS, res.message)
        self.assertIn(
            getattr(
                LC,
                "ROLLUP_REFUSED_NONCONFORMING_ROWS",
                "nonconforming-orchestrator-rows",
            ),
            res.findings,
            f"the rollup must refuse non-conforming rows: {res.findings}",
        )
        self.assertIn("not a typed child-tracking row", res.message)
        self.assertTrue(orch.is_file(), "the un-conforming plan must stay in pending/")

    def test_retired_orchestrator_file_states_items_were_superseded_in_body(self):
        """E-03 / E-04: A proceeding retirement writes the honest superseded statement beside the checklist.

        Pins F-2: a retired parent in executed/ states in its body that its items were superseded,
        its checkboxes remain unchecked, and post-transition lint conforms.
        """
        from agent_workflows import ipd_lifecycle as LC
        from agent_workflows import ipd_lint as L

        # Build an orchestrator with conforming typed child-tracking rows
        orch = self.make_set("honest", [("aaa111", 1, "executed", "executed")])

        res = self.retire(orch, "honest", apply=True)
        self.assertEqual(res.exit_code, LC.EXIT_OK, f"{res.message} {res.findings}")
        dest = (
            self.root
            / ".aw"
            / "records"
            / "plans"
            / "executed"
            / "20260906-honest-00-orc000-synthetic.ipd.md"
        )
        self.assertTrue(dest.is_file(), "retired orchestrator must land in executed/")
        dest_text = dest.read_text(encoding="utf-8")
        checklist_section = support.section(
            dest_text,
            "## Detailed Implementation Checklist (TODO)",
            "## Validation",
        )
        self.assertIn(
            LC.ROLLUP_SUPERSEDED_STATEMENT,
            checklist_section,
            "the retired orchestrator body beside the checklist must state its items were superseded",
        )
        self.assertIn("- [ ] E-01 CONFIRM aaa111 REACHED executed", dest_text)
        self.assertNotIn(
            "- [x] E-01", dest_text, "items must NOT be marked complete ([x])"
        )
        lint_res = L.lint_file(dest, checkpoint="post-transition")
        self.assertEqual(
            lint_res.disposition,
            "conforming",
            f"post-transition lint failed: {lint_res.diagnostics}",
        )


class RetirementDocumentationMatchesCodeTests(unittest.TestCase):
    """Spec 95mon-hep29 R-2 / R-11: generated AGENTS.md prose, repo AGENTS.md, and fresh installs match terminal-child retirement."""

    _STALE_CLAIMS = (
        "once every child of its Set is `executed`",
        "EVERY child being `executed` and on nothing else qualifying",
        "once every child is `executed`",
    )
    _EXEC_SET_EXPECTED_PHRASES = (
        "once every child of its Set has reached a TERMINAL status ON DISK (`executed`, `superseded`, or `not-executed`)",
        "Retirement is gated on EVERY child having reached a TERMINAL status (`executed`, `superseded`, or `not-executed`)",
        "while an `executed:` dependency edge still requires `executed`",
    )
    _EXEC_SET_RETIREMENT_PREFIXES = (
        "WHAT THE RUNNER DOES FOR YOU",
        "WHAT RETIREMENT DELIBERATELY REFUSES",
    )
    _PLANS_README_EXPECTED_PHRASES = (
        "AN ORCHESTRATOR HOLDS ORCHESTRATION, NOT WORK OF ITS OWN",
        "the runner RETIRES an orchestrator once every child has reached a terminal status (`executed`, `superseded`, or `not-executed`)",
        "while an `executed:` dependency edge still requires `executed`",
    )

    def _assert_plans_readme_retirement_guidance(
        self, plans_readme_text: str, label: str
    ) -> None:
        normalized = " ".join(plans_readme_text.split())
        for phrase in self._PLANS_README_EXPECTED_PHRASES:
            self.assertIn(
                phrase,
                normalized,
                f"{label} missing relocated terminal-child retirement phrase: {phrase!r}",
            )
        for stale in self._STALE_CLAIMS:
            self.assertNotIn(
                stale,
                normalized,
                f"{label} still contains stale executed-only claim: {stale!r}",
            )
        self.assertNotIn("\u2014", plans_readme_text, f"em dash forbidden in {label}")
        self.assertNotIn("\u2013", plans_readme_text, f"en dash forbidden in {label}")

    def _assert_exec_set_retirement_guidance(
        self, exec_set_text: str, label: str
    ) -> None:
        normalized = " ".join(exec_set_text.split())
        for phrase in self._EXEC_SET_EXPECTED_PHRASES:
            self.assertIn(
                phrase,
                normalized,
                f"{label} missing relocated terminal-child retirement phrase: {phrase!r}",
            )
        for stale in self._STALE_CLAIMS:
            self.assertNotIn(
                stale,
                normalized,
                f"{label} still contains stale executed-only claim: {stale!r}",
            )
        retirement_lines = [
            line
            for line in exec_set_text.splitlines()
            if any(line.startswith(p) for p in self._EXEC_SET_RETIREMENT_PREFIXES)
        ]
        self.assertEqual(
            len(retirement_lines),
            len(self._EXEC_SET_RETIREMENT_PREFIXES),
            f"{label} did not emit both runner retirement paragraphs",
        )
        self.assertNotIn("\u2014", exec_set_text, f"em dash forbidden in {label}")
        self.assertNotIn("\u2013", exec_set_text, f"en dash forbidden in {label}")

    def test_agents_pointer_prose_documents_terminal_child_retirement_for_both_layouts(
        self,
    ):
        """Generated pointer prose, installed plans/README.md, and installed exec-set.md match terminal-child retirement for aw and legacy layouts."""
        from agent_workflows import engine

        for layout, plans_rel, exec_set_rel in (
            (
                "aw",
                ".aw/records/plans/README.md",
                ".aw/system/workflows/exec-set/exec-set.md",
            ),
            (
                "legacy",
                ".agents/plans/README.md",
                ".agents/workflows/exec-set/exec-set.md",
            ),
        ):
            with self.subTest(layout=layout):
                prose = engine.agents_pointer_prose(target_layout=layout)
                self.assertIn(
                    exec_set_rel,
                    prose,
                    f"layout={layout!r} missing exec-set.md trigger",
                )
                self.assertIn(
                    "aw host capabilities",
                    prose,
                    f"layout={layout!r} missing aw host capabilities trigger",
                )
                self.assertIn(
                    "terminal-child orchestrator retirement",
                    prose,
                    f"layout={layout!r} missing terminal-child orchestrator retirement trigger",
                )
                for stale in self._STALE_CLAIMS:
                    self.assertNotIn(
                        stale,
                        prose,
                        f"layout={layout!r} still contains stale executed-only claim: {stale!r}",
                    )
                self.assertNotIn("\u2014", prose, "em dash forbidden in pointer prose")
                self.assertNotIn("\u2013", prose, "en dash forbidden in pointer prose")

                with tempfile.TemporaryDirectory() as tmp_dir:
                    repo = support.init_repo(Path(tmp_dir))
                    if layout == "legacy":
                        wf_dir = repo / ".agents" / "workflows"
                        wf_dir.mkdir(parents=True)
                        (wf_dir / "index.md").write_text(
                            "# Workflows\n", encoding="utf-8"
                        )
                        support.git(repo, "add", ".")
                        support.git(repo, "commit", "-m", "seed legacy layout")
                    res = engine.install_into_repo(
                        repo,
                        support.SOURCE_WORKFLOWS,
                        dry_run=False,
                        backup=False,
                        prune=False,
                        yes=True,
                        no_color=True,
                        target_layout=layout,
                    )
                    self.assertFalse(res.get("errors"), res)
                    plans_readme = (repo / plans_rel).read_text(encoding="utf-8")
                    self._assert_plans_readme_retirement_guidance(
                        plans_readme, f"installed {plans_rel} ({layout})"
                    )
                    exec_set_doc = (repo / exec_set_rel).read_text(encoding="utf-8")
                    self._assert_exec_set_retirement_guidance(
                        exec_set_doc, f"installed {exec_set_rel} ({layout})"
                    )

    def test_repo_agents_md_matches_generated_managed_block(self):
        """This repository's AGENTS.md contains the synchronized aw-layout managed block."""
        from agent_workflows import engine

        agents_md = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        expected_block = engine.agents_managed_block(target_layout="aw").strip()
        self.assertIn(
            expected_block,
            agents_md,
            "AGENTS.md managed block is out of sync with engine.agents_managed_block('aw')",
        )

    def test_fresh_install_writes_terminal_child_retirement_guidance(self):
        """A fresh install writes terminal-child retirement guidance across AGENTS.md, plans/README.md, and exec-set.md with no stale claims."""
        from agent_workflows import engine

        with tempfile.TemporaryDirectory() as tmp_dir:
            repo = support.init_repo(Path(tmp_dir))
            proc = support.run_installer(repo)
            self.assertEqual(
                proc.returncode,
                0,
                f"Installer failed: {proc.stderr}\n{proc.stdout}",
            )
            agents_md = (repo / "AGENTS.md").read_text(encoding="utf-8")
            parsed = engine.parse_aw_block(agents_md)
            self.assertTrue(
                parsed.found, "fresh install must write an aw:block into AGENTS.md"
            )
            pointer_sections = [s.body for s in parsed.sections if s.slug == "pointer"]
            self.assertEqual(
                len(pointer_sections),
                1,
                "fresh install must write one aw:pointer section",
            )
            pointer_body = pointer_sections[0]
            self.assertIn(
                ".aw/system/workflows/exec-set/exec-set.md",
                pointer_body,
                "fresh install AGENTS.md missing exec-set.md trigger",
            )
            self.assertIn(
                "aw host capabilities",
                pointer_body,
                "fresh install AGENTS.md missing aw host capabilities trigger",
            )
            self.assertIn(
                "terminal-child orchestrator retirement",
                pointer_body,
                "fresh install AGENTS.md missing terminal-child orchestrator retirement trigger",
            )
            for stale in self._STALE_CLAIMS:
                self.assertNotIn(
                    stale,
                    pointer_body,
                    f"fresh install AGENTS.md contains stale claim: {stale!r}",
                )
            self.assertNotIn(
                "\u2014", pointer_body, "em dash forbidden in fresh install AGENTS.md"
            )
            self.assertNotIn(
                "\u2013", pointer_body, "en dash forbidden in fresh install AGENTS.md"
            )
            plans_readme = (repo / ".aw" / "records" / "plans" / "README.md").read_text(
                encoding="utf-8"
            )
            self._assert_plans_readme_retirement_guidance(
                plans_readme, "fresh install .aw/records/plans/README.md"
            )
            exec_set_doc = (
                repo / ".aw" / "system" / "workflows" / "exec-set" / "exec-set.md"
            ).read_text(encoding="utf-8")
            self._assert_exec_set_retirement_guidance(
                exec_set_doc, "fresh install .aw/system/workflows/exec-set/exec-set.md"
            )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

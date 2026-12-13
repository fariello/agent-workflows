"""Tests for the frozen attention-view contracts (Set attnview, Order 01).

Table-driven, stdlib unittest, zero dependencies. Verifies:
- the class enum + tree-policy inventory shapes;
- the PURE, TOTAL per-tree mapping (coverage test: mapping keys == each tree's canonical native enum);
- the spec transition/authority table + the anti-self-approval floor is stated;
- the gate per-kind validators + output-safety rules;
- the workflow-history record grammar + last_history_at derivation;
- the closed stable rule-id catalog + the detail-escaping policy;
- that the on-disk fixtures parse / are rejected as intended.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agent_workflows import artifact_meta as meta
from agent_workflows import attention_contract as A
from agent_workflows import plans
from agent_workflows import research_contract
from tests.record_builder import RecordBuilder

import pytest

pytestmark = pytest.mark.core

FIX = Path(__file__).parent / "fixtures" / "attnview"


class EnumAndPolicyTests(unittest.TestCase):
    def test_five_classes(self):
        self.assertEqual(
            A.ATTENTION_CLASSES,
            frozenset(("ready", "active", "blocked", "done", "parked")),
        )
        self.assertEqual(set(A.ATTENTION_CLASS_ORDER), A.ATTENTION_CLASSES)

    def test_tree_policy_tracked_and_excluded(self):
        tracked = {p.name for p in A.TREE_POLICY if p.tracked}
        self.assertEqual(
            tracked, {"specs", "plans", "research", "backlog", "releases", "prompts"}
        )
        for p in A.TREE_POLICY:
            if p.tracked:
                self.assertTrue(p.owner, f"tracked tree {p.name} needs an owner")
            else:
                self.assertTrue(p.reason, f"excluded tree {p.name} needs a rationale")
        # the evergreen prompt LIBRARY is an explicitly excluded tree (distinct from .agents/prompts)
        self.assertIn("docs-prompts", {p.name for p in A.TREE_POLICY if not p.tracked})

    def test_nonartifact_names(self):
        for n in (
            "README.md",
            "conformance-results-template.md",
            "00-README-index.md",
            "some-index.md",
        ):
            self.assertTrue(A.is_nonartifact_name(n), n)
        for n in ("20260808-attnview-01-abc123-x.md", "s.md", "a-real-spec.md"):
            self.assertFalse(A.is_nonartifact_name(n), n)


class MappingTotalityTests(unittest.TestCase):
    """The load-bearing guard (spec Section 6 / A2): mapping keys == each tree's canonical native enum."""

    def test_mapping_totality_and_class_of(self):
        from agent_workflows import releases

        self.assertEqual(set(A.CLASS_MAPS["specs"].keys()), set(A.SPEC_STATUSES))
        self.assertEqual(set(A.CLASS_MAPS["plans"].keys()), set(plans.RECOGNIZED))
        self.assertEqual(
            set(A.CLASS_MAPS["research"].keys()), set(research_contract.STATUSES)
        )
        self.assertEqual(
            set(A.CLASS_MAPS["releases"].keys()), set(releases.RELEASE_STATUSES)
        )
        for tree, frag in A.CLASS_MAPS.items():
            for status, cls in frag.items():
                self.assertIn(cls, A.ATTENTION_CLASSES, f"{tree}:{status} -> {cls}")

        self.assertEqual(A.class_of("specs", "implemented"), "done")
        self.assertEqual(A.class_of("plans", "approved"), "ready")
        self.assertEqual(A.class_of("plans", "auto-approved"), "ready")
        self.assertEqual(A.class_of("research", "active"), "active")
        with self.assertRaises(A.UnknownNativeStatus):
            A.class_of("specs", "frobnicated")
        with self.assertRaises(A.UnknownNativeStatus):
            A.class_of("prompts", "anything")


class TransitionAuthorityTests(unittest.TestCase):
    def test_legal_and_illegal(self):
        self.assertTrue(A.transition_allowed("reviewed", "approved"))
        self.assertTrue(A.transition_allowed("approved", "implementing"))
        self.assertTrue(A.transition_allowed("implementing", "implemented"))
        self.assertFalse(A.transition_allowed("draft", "implemented"))
        self.assertFalse(A.transition_allowed("implemented", "approved"))

    def test_authority_and_floor(self):
        self.assertEqual(A.TRANSITION_AUTHORITY["->approved"]["who"], "human")
        self.assertTrue(
            A.TRANSITION_AUTHORITY["->approved"].get("by_human")
            or A.TRANSITION_AUTHORITY["->approved"].get("human_token")
        )
        self.assertTrue(A.TRANSITION_AUTHORITY["->implemented"]["evidence"])
        # The anti-self-approval floor requires an explicit --by-human attestation speed bump (revised 2026-08-15).
        self.assertIn("--by-human", A.APPROVAL_FLOOR)
        self.assertIn("INSUFFICIENT", A.APPROVAL_FLOOR)

    def test_reviewed_transition_is_attested(self):
        """revsweep `27xuw-yag50` E-04: `->reviewed` carries a `review_record` requirement.

        It had NO entry at all before, which is the hole this plan closed: `aw specs set reviewed`
        succeeded with no review, no findings, and no record, while the same claim on a plan was
        policed. This asserts the entry exists AND that it is the record kind rather than being
        mis-declared as a `--evidence` citation (there is no `--evidence` flag on this transition, so
        declaring `evidence: True` would make it unsatisfiable).
        """
        entry = A.TRANSITION_AUTHORITY["->reviewed"]
        self.assertTrue(entry["review_record"])
        self.assertFalse(entry["evidence"])
        self.assertFalse(entry["by_human"])
        self.assertFalse(entry["human_token"])
        self.assertEqual(entry["who"], "reviewer")

    def test_approval_floor_states_the_review_record_requirement_and_its_limit(self):
        """The floor is the human-readable contract, so a new requirement must appear IN it.

        And it must appear WITH its honest limit: the attestation proves a review occurred and was
        recorded, never that it was competent. Overselling it is the failure mode the plan named.
        """
        self.assertIn("REVIEW RECORD", A.APPROVAL_FLOOR)
        self.assertIn("Subject-Id", A.APPROVAL_FLOOR)
        self.assertIn("does NOT prove the review was competent", A.APPROVAL_FLOOR)

    def test_every_authority_key_is_a_reachable_transition(self):
        """An authority entry for a transition the graph forbids would be dead, unfireable config.

        Asserted rather than eyeballed because the entry added by `27xuw-yag50` is the first one whose
        target is a NON-terminal status, so the pairing with `SPEC_TRANSITIONS` is newly load-bearing.
        """
        reachable = {new for allowed in A.SPEC_TRANSITIONS.values() for new in allowed}
        legacy = [k for k in A.TRANSITION_AUTHORITY if k.startswith("->")]
        paired = [k for k in A.TRANSITION_AUTHORITY if not k.startswith("->")]
        self.assertTrue(
            legacy, "the legacy target-only spec keys must survive the widening"
        )
        for key in legacy:
            self.assertIn(
                key[2:],
                reachable,
                f"{key} has authority but no legal transition reaches it",
            )
        # lifepol 31dov-jij72: a pair key `<type>:<src>-><target>` (or `<type>:*-><target>`) must name a
        # canonical type and a transition that type's own graph admits from at least one source.
        for key in paired:
            kind, sep, transition = key.partition(":")
            self.assertEqual(sep, ":", f"malformed authority key {key!r}")
            self.assertIn(kind, A.CANONICAL_ARTIFACT_TYPES, f"unknown type in {key!r}")
            src, arrow, target = transition.partition("->")
            self.assertEqual(arrow, "->", f"malformed authority key {key!r}")
            vocab = A.ARTIFACT_STATUS_VOCABULARY[kind]
            sources = sorted(vocab) if src == "*" else [src]
            self.assertTrue(
                any(A.transition_legal(kind, s, target) for s in sources),
                f"{key} has authority but no legal {kind} transition reaches it",
            )


class GateTests(unittest.TestCase):
    def test_gate_kinds(self):
        self.assertEqual(
            A.GATE_KINDS,
            frozenset(("artifact", "decision", "todo", "issue", "date", "external")),
        )

    def test_gate_ref_validators(self):
        self.assertTrue(A.validate_gate_ref("date", "2026-08-08"))
        self.assertFalse(A.validate_gate_ref("date", "2026-8-8"))
        self.assertTrue(A.validate_gate_ref("issue", "https://example.com/issues/1"))
        self.assertFalse(
            A.validate_gate_ref("issue", "javascript:alert(1)")
        )  # non-http rejected
        self.assertFalse(A.validate_gate_ref("issue", "http://"))
        self.assertTrue(A.validate_gate_ref("artifact", ".agents/plans/x.md#anchor"))
        self.assertFalse(
            A.validate_gate_ref("artifact", "../escape.md")
        )  # repo-escaping rejected
        self.assertFalse(A.validate_gate_ref("artifact", "/abs/path.md"))
        self.assertTrue(A.validate_gate_ref("decision", "D124"))
        self.assertTrue(A.validate_gate_ref("decision", "D22b"))
        self.assertFalse(A.validate_gate_ref("decision", "not-a-decision"))
        self.assertTrue(A.validate_gate_ref("todo", "TODO-14"))
        self.assertTrue(A.validate_gate_ref("external", "vendor-ticket-9"))
        self.assertFalse(A.validate_gate_ref("external", ""))
        self.assertFalse(A.validate_gate_ref("bogus-kind", "x"))

    def test_output_safety(self):
        self.assertTrue(A.is_safe_descriptive("a normal single line"))
        self.assertFalse(A.is_safe_descriptive("x" * (A.MAX_DESCRIPTIVE_LEN + 1)))
        self.assertFalse(A.is_safe_descriptive("line1\nline2"))
        self.assertFalse(A.is_safe_descriptive("bell\x07here"))
        self.assertFalse(A.is_safe_descriptive("esc\x1b[31mred"))
        self.assertFalse(A.is_safe_descriptive("bidi\u202ereversed\u202c"))


class HistoryTests(unittest.TestCase):
    """The `last_history_at` derivation (spec Section 8.5) and the ONE newest-record rule under it.

    WHY THE NEWEST-FIRST CASE BELOW IS THE LOAD-BEARING ONE (plan `36hub-bih34` E-02/E-06, finding F-13).
    This class used to hold a single OLDEST-FIRST fixture, and an oldest-first fixture cannot tell
    the two candidate rules apart: its first and last records are both its extreme dates, so a
    reader taking the LAST record passes it while being wrong about every real artifact. That is why
    the contradiction between this derivation and `plan_readiness.extract_newest_history_entry`
    survived a review of the spec that introduced it, and why it stayed invisible for specs and
    backlog (slimmed to one record, where first and last coincide) while being wrong on 373 of 679
    multi-record plans. Keep BOTH fixtures: the newest-first one is the one that fails if the rule
    regresses.
    """

    def test_newest_first_section_yields_its_newest_record(self):
        # THE REAL SHAPE every writer produces: `status_set` PREPENDS, so the section is newest-first
        # and the artifact's current state is the FIRST record. A reader taking the last record
        # reports 2026-08-01 here, i.e. the date this plan was CREATED, as the date it was last
        # touched - the exact misreading measured on 534 live artifacts.
        lines = [
            "- 2026-08-08 approved (z): approved.",
            "not a record",
            "- 2026-08-05 reviewed (y): reviewed.",
            "- 2026-08-01 draft (x): created.",
        ]
        self.assertEqual(meta._last_history_at(lines), "2026-08-08")
        self.assertEqual(
            meta._newest_history_record(lines), "- 2026-08-08 approved (z): approved."
        )

    def test_last_history_at(self):
        # The legacy OLDEST-FIRST fixture, kept because a minority of real artifacts are written that
        # way and must still resolve. It is NOT evidence about the rule: see the class docstring.
        lines = [
            "- 2026-08-01 draft (x): created.",
            "- 2026-08-05 reviewed (y): reviewed.",
            "not a record",
            "- 2026-08-08 approved (z): approved.",
        ]
        self.assertEqual(meta._last_history_at(lines), "2026-08-01")
        self.assertIsNone(meta._last_history_at(["no records here", "- bad date line"]))
        self.assertIsNone(meta._newest_history_record([]))

    def test_the_newest_record_rule_is_single_sourced(self):
        """`plan_readiness` must CONSUME the rule, not re-implement it (E-02's single-source demand).

        Two readers of "which record is newest" disagreed once already and the disagreement was a
        live bug; this asserts they cannot disagree again, by checking the plan-side reader returns
        exactly what the shared rule returns for a section whose first and last records differ.
        """
        from agent_workflows import plan_readiness as PR

        text = (
            "# IPD: x\n\n"
            "- Status: approved\n\n"
            "## Workflow history\n\n"
            "- 2026-09-03 approved (aw set): newest.\n"
            "- 2026-09-01 draft (aw set): oldest.\n\n"
            "## Goal\n"
        )
        self.assertEqual(
            PR.extract_newest_history_entry(text),
            "- 2026-09-03 approved (aw set): newest.",
        )
        self.assertEqual(
            PR.extract_newest_history_entry(text),
            meta._newest_history_record(
                [
                    "- 2026-09-03 approved (aw set): newest.",
                    "- 2026-09-01 draft (aw set): oldest.",
                ]
            ),
        )


class RuleCatalogTests(unittest.TestCase):
    def test_catalog_closed_and_named(self):
        # Every rule id is stable and namespaced; the set is closed (one per violation class).
        for rid in A.RULE_IDS:
            self.assertTrue(rid.startswith("attention."), rid)
        self.assertIn("attention.unclassified-tree", A.RULE_IDS)
        self.assertIn("attention.unsafe-field", A.RULE_IDS)

    def test_detail_escaping_keeps_one_line(self):
        detail = "tab\there\nnewline\\backslash"
        esc = A.escape_detail(detail)
        self.assertNotIn("\n", esc)
        self.assertNotIn("\t", esc)
        self.assertIn("\\t", esc)
        self.assertIn("\\n", esc)


class FixtureParseTests(unittest.TestCase):
    """The committed fixtures parse (valid) or are rejected (violations) per the contract."""

    def _read_status(self, path):
        for line in path.read_text(encoding="utf-8").splitlines():
            value = meta.spec_status_bullet(line)
            if value is not None:
                return value
        return None

    def test_valid_specs_have_bare_enum_status_and_map(self):
        statuses = (
            "approved",
            "deferred",
            "draft",
            "implemented",
            "implementing",
            "parked",
            "reviewed",
            "superseded",
            "to-review",
        )
        with tempfile.TemporaryDirectory() as tmp:
            for spec_status in statuses:
                gate_lines = (
                    "- Gate-Kind: issue\n"
                    "- Gate-Ref: https://example.com/issues/1\n"
                    "- Gate-Summary: waiting on an upstream decision\n"
                    if spec_status == "deferred"
                    else ""
                )
                text = (
                    f"# Spec: {spec_status}\n\n"
                    f"- Status: {spec_status}\n"
                    f"{gate_lines}\n"
                    "## Workflow history\n\n"
                    "- 2026-08-08 draft (fixture): created.\n"
                )
                (Path(tmp) / f"{spec_status}.md").write_text(text, encoding="utf-8")
            for f in sorted(Path(tmp).glob("*.md")):
                status = self._read_status(f)
                self.assertIsNotNone(status, f"{f.name}: no bare-enum - Status: bullet")
                self.assertIn(
                    status, A.SPEC_STATUSES, f"{f.name}: {status} not a spec status"
                )
                self.assertIn(A.class_of("specs", status), A.ATTENTION_CLASSES)

    def test_trailing_prose_status_is_rejected(self):
        # The grammar requires a bare token; the trailing-prose fixture must NOT parse as a bare status.
        f = FIX / "violations" / "status-trailing-prose.md"
        self.assertIsNone(
            self._read_status(f),
            "trailing-prose status must not match the bare-enum grammar",
        )

    def test_unknown_status_fixture_is_unmapped(self):
        f = FIX / "violations" / "unknown-status.md"
        status = self._read_status(f)
        self.assertEqual(status, "frobnicated")
        with self.assertRaises(A.UnknownNativeStatus):
            A.class_of("specs", status)

    def test_unsafe_field_fixture_is_unsafe(self):
        f = FIX / "violations" / "unsafe-field.md"
        summary = meta.read_text(
            f.read_text(encoding="utf-8"), record_type="spec"
        ).fields.get("gate_summary")
        self.assertIsNotNone(summary)
        self.assertFalse(A.is_safe_descriptive(summary))  # over-length

    def test_simulated_unreadable_and_symlink(self):
        # Non-committable violation classes, simulated in a temp tree (never committed).
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            outside = root / "outside.md"
            outside.write_text("secret\n", encoding="utf-8")
            repo = root / "repo"
            repo.mkdir()
            link = repo / "escape.md"
            try:
                link.symlink_to(outside)
                # a symlink target escaping the repo root -> unstable-path class
                resolved = link.resolve()
                self.assertFalse(str(resolved).startswith(str(repo.resolve())))
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable on this platform")


def _scan_root_covers_tree(root: str, tree: str) -> bool:
    """True when scan root ``root`` causes tree ``tree``'s records to be walked.

    THE THREE NAIVE FORMS ARE MEASURED WRONG and are recorded here so the next reader does not
    "simplify" this back into one of them (all measured at HEAD ``cdace6a5``):

    (a) SUBSTRING, ``any(tree in root ...)``. It happens to give the right answers today, but it
        matches any root whose TEXT contains the tree name, so an unrelated path (``.agents/releases-
        archive``, a ``docs/plans-notes``) would be reported as covering a tree it never walks. It
        tests spelling, not containment.
    (b) CLASSIFY-ONLY, ``_classify_tree(root).name == tree``. It fails on an ANCESTOR root:
        ``_classify_tree('.agents/docs')`` returns ``None`` while ``.agents/docs`` is precisely the
        root under which the ``specs`` (``.agents/docs/specs``) and ``research``
        (``.agents/docs/research``) policy roots live. Measured over the legacy ``.agents/``-only
        root set, this form reports ``specs`` and ``research`` UNCOVERED, which is wrong.
    (c) TREE-NAME-ONLY policy lookup, ``next(p for p in TREE_POLICY if p.name == t)``. It RAISES
        ``StopIteration`` for a tracked tree with no policy. That cannot arise through the derived
        ``TRACKED_TREES``, but it is exactly what the mutation test constructs, so the lookup below is
        written defensively (``next(..., None)``) rather than assuming a policy exists.

    THE FORM USED HERE accepts a root that IS the policy root, is INSIDE it, CONTAINS it (the
    ancestor case (b) misses), or CLASSIFIES to it (which is what resolves the ``.aw/records/<type>``
    twin spelling through ``attention._classify_tree``'s rewrite).
    """

    from agent_workflows import attention as ATT

    pol = next((p for p in A.TREE_POLICY if p.name == tree), None)
    if pol is None:
        return False
    r = root.replace("\\", "/")
    proot = pol.root.replace("\\", "/")
    if r == proot or r.startswith(proot + "/"):
        return True  # the root is, or is inside, the tree
    if proot.startswith(r + "/"):
        return True  # the root is an ANCESTOR of the tree (e.g. .agents/docs -> specs)
    classified = ATT._classify_tree(r)
    return classified is not None and classified.name == tree


class TrackedTreeScanCoverageTests(unittest.TestCase):
    """durablecapture-02 (`23nez-zab52`) E-04: every TRACKED tree must have at least one SCAN root.

    THE DRIFT THIS EXISTS TO STOP, which actually happened: ``releases`` was declared tracked in
    ``TREE_POLICY``, carried a complete status map, and matched NO entry in
    ``artifact_core.SCAN_ROOTS``, so every release record was invisible to ``aw attention`` while the
    view still reported ``valid: true``. It reported valid because ``attention.scan`` raises
    ``attention.unclassified-tree`` only for paths under ``.agents/``, so a ``.aw/records/`` file
    under no scanned root is dropped SILENTLY. Two lists encoded one fact and they diverged with no
    test in between.

    WHAT THIS GUARD PROVES, AND WHAT IT DOES NOT. It proves DECLARATION: a tracked tree has SOME scan
    root. It does NOT prove REACHABILITY: that the tree's records actually ARRIVE in the view.
    Measured, so this limit is a fact and not a caveat: with only ``.agents/releases`` in
    ``SCAN_ROOTS`` this guard is GREEN while ``attention.scan`` still yields ZERO releases items,
    because ``releases._releases_dir`` writes and reads ``.aw/records/releases`` and no
    ``.agents/releases`` directory exists in this repository. So a reader must not treat this passing
    as evidence that a tree is surfaced; `ReleaseRecordsReachTheViewTests` below asserts reachability
    for releases specifically, and E-05 mutation 3 proves the gap is real.

    THE CHECK IS DELIBERATELY ONE-DIRECTIONAL (tracked tree -> scan root, never the reverse).
    ``SCAN_ROOTS`` legitimately contains entries that are NOT tracked trees, because it is the shared
    tracked-TEXT enumeration for the citation/dangling tools, not a list of lifecycle trees: four root
    docs (``DECISIONS.md``, ``TODO.md``, ``README.md``, ``ARCHITECTURE.md``), the ``.agents/docs``
    ancestor, and three deliberately EXCLUDED trees (``.aw/records/walkthroughs``,
    ``.aw/records/roadmaps``, ``.aw/records/prompt-library``). A symmetric assertion would fail
    immediately and WRONGLY on all eight, so do not "fix" this into one.
    """

    def test_every_tracked_tree_has_a_scan_root(self):
        from agent_workflows import artifact_core as core
        from agent_workflows import attention as ATT

        uncovered = [
            t
            for t in A.TRACKED_TREES
            if not any(_scan_root_covers_tree(r, t) for r in core.SCAN_ROOTS)
        ]
        self.assertEqual(uncovered, [])

        self.assertIsNone(ATT._classify_tree(".agents/docs"))
        self.assertTrue(_scan_root_covers_tree(".agents/docs", "specs"))
        self.assertTrue(_scan_root_covers_tree(".agents/docs", "research"))
        self.assertTrue(_scan_root_covers_tree(".aw/records/specs", "specs"))
        self.assertTrue(_scan_root_covers_tree(".aw/records/releases", "releases"))
        self.assertFalse(_scan_root_covers_tree("DECISIONS.md", "releases"))

        pre_fix_roots = tuple(r for r in core.SCAN_ROOTS if not r.endswith("/releases"))
        uncovered = [
            t
            for t in A.TRACKED_TREES
            if not any(_scan_root_covers_tree(r, t) for r in pre_fix_roots)
        ]
        self.assertEqual(uncovered, ["releases"])


class TrackedTreeReachabilityTests(unittest.TestCase):
    """smallfix-01 (`54sat-pec49`), backlog `65wim-xub87`: assert per-tree REACHABILITY through `attention.scan`.

    `TrackedTreeScanCoverageTests` proves declaration (each tracked tree has a scan root), not
    reachability (records actually arrive in the view). This synthesizes one minimal valid record per
    tracked tree in a temp repo under its load-bearing `.aw/records/<tree>/` root, asserting
    `attention.scan` returns the record with its declared attention class and zero drift.
    """

    _TREES = ("specs", "plans", "research", "backlog", "releases", "prompts")

    def _materialize_tree_fixture(self, tree: str, root: Path) -> None:
        rb = RecordBuilder(root)
        if tree == "specs":
            rb.spec(
                id6="sp0001",
                set="sp0001",
                when="2026-01-01",
                slug="test",
                status="draft",
                history=["- 2026-01-01 draft (t): init"],
            )
        elif tree == "plans":
            rb.plan(
                id6="pl0001",
                title="Plan",
                status="to-review",
                set="set",
                order=1,
                plan_role="child",
                when="2026-01-01",
                slug="test",
            )
        elif tree == "research":
            rb.research(
                id6="rs0001",
                status="todo",
                set="rs0001",
                when="2026-01-01",
                slug="test",
            )
        elif tree == "backlog":
            rb.backlog(
                id6="bk0001",
                status="open",
                set="bk0001",
                priority="high",
                work_kind="feature",
                summary="test",
                when="2026-01-01",
                slug="test",
            )
        elif tree == "releases":
            rb.release(
                id6="rl0001",
                status="planned",
                set="rl0001",
                version="1.0.0",
                when="2026-01-01",
                slug="test",
            )
        elif tree == "prompts":
            rb.prompt(
                id6="pr0001",
                status="pending",
                set="pr0001",
                when="2026-01-01",
                slug="test",
            )
        else:
            raise AssertionError(f"missing fixture for tracked tree {tree!r}")

    def test_every_tracked_tree_records_reach_the_view(self):
        from agent_workflows import attention as ATT

        for tree in A.TRACKED_TREES:
            with self.subTest(tree=tree):
                self.assertIn(
                    tree, self._TREES, f"missing fixture for tracked tree {tree!r}"
                )
                with tempfile.TemporaryDirectory() as d:
                    root = Path(d)
                    self._materialize_tree_fixture(tree, root)
                    items, drift = ATT.scan(root)
                    tree_items = [i for i in items if i.tree == tree]
                    self.assertEqual(
                        len(tree_items),
                        1,
                        f"tree {tree!r} returned {len(tree_items)} items, expected 1",
                    )
                    expected_class = A.CLASS_MAPS[tree][tree_items[0].native_status]
                    self.assertEqual(
                        tree_items[0].attention_class,
                        expected_class,
                        f"tree {tree!r} class mismatch: {tree_items[0].attention_class} != {expected_class}",
                    )
                    self.assertEqual(
                        drift, [], f"tree {tree!r} reported drift: {drift}"
                    )


class ReviewsTreeIsDecidedTests(unittest.TestCase):
    """durablecapture-02 (`23nez-zab52`) E-03: `reviews` is an EXPLICIT exclusion, not an omission."""

    def test_reviews_is_excluded_with_a_rationale(self):
        from agent_workflows import artifact_core as core

        pol = next((p for p in A.TREE_POLICY if p.name == "reviews"), None)
        self.assertIsNotNone(pol, "the reviews tree must be inventoried, not absent")
        assert pol is not None
        self.assertFalse(pol.tracked)
        self.assertEqual(pol.owner, "")
        self.assertIn("Status:", pol.reason)
        self.assertNotIn("reviews", A.CLASS_MAPS)
        with self.assertRaises(A.UnknownNativeStatus):
            A.class_of("reviews", "anything")
        self.assertFalse(
            any(_scan_root_covers_tree(r, "reviews") for r in core.SCAN_ROOTS)
        )


class ReleaseRecordsReachTheViewTests(unittest.TestCase):
    """durablecapture-02 (`23nez-zab52`) E-02: assert REACHABILITY, through `attention.scan`.

    The defect this closes was a correct map that nothing ever called, so asserting `class_of`
    directly would not have caught it. These synthesize records in a temp repo rather than reading the
    one live record in this checkout, which would break the day that release ships, and they assert no
    total item count (every count in this plan's history went stale).
    """

    def _scan_synth(self, status: str, subdir: str):
        from agent_workflows import attention as ATT

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            id6 = f"relr0{status[0]}"
            if subdir:
                p = RecordBuilder(root).materialize(
                    id6=id6,
                    record_type="release",
                    destination=f"releases/{subdir}20260101-rel-01-{id6}-x.release.md",
                    fields={
                        "status": status,
                        "set": "rel",
                        "version": "9.9.9",
                    },
                    body="\n# Release: 9.9.9\n",
                )
            else:
                p = RecordBuilder(root).release(
                    id6=id6,
                    set="rel",
                    order=1,
                    when="2026-01-01",
                    slug="x",
                    status=status,
                    version="9.9.9",
                    history=[f"- 2026-01-01 {status} (r): n"],
                )
            assert isinstance(p, Path)
            rel = p.relative_to(root).as_posix()
            self.assertTrue(
                rel.startswith(f".aw/records/releases/{subdir}"),
                f"expected release under {subdir!r}, got {rel}",
            )
            items, drift = ATT.scan(root)
            return [i for i in items if i.tree == "releases"], drift, rel

    def test_every_release_status_reaches_its_declared_class_through_scan(self):
        from agent_workflows import releases

        # Both layouts are in live use: FLAT (the live record) and a `<status>/` SUBDIRECTORY.
        for subdir in ("", "planned/"):
            for status in releases.RELEASE_STATUSES:
                got, drift, rel = self._scan_synth(status, subdir)
                self.assertEqual(
                    [i.path for i in got], [rel], f"{status} @ {subdir!r} not scanned"
                )
                self.assertEqual(got[0].native_status, status)
                self.assertEqual(
                    got[0].attention_class,
                    A.CLASS_MAPS["releases"][status],
                    f"{status} @ {subdir!r} got the wrong class",
                )
                self.assertEqual(drift, [])

    def test_the_release_readme_is_not_an_artifact(self):
        """The tree's README must be dropped by `is_nonartifact_name`, not counted as a record."""

        self.assertTrue(A.is_nonartifact_name("README.md"))


if __name__ == "__main__":
    unittest.main()

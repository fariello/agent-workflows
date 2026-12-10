"""Behavioral round-trip tests for build_clustered_name and parse_clustered (IPD 25fop-ciw50).

Restores behavioral coverage asserting that build_clustered_name and parse_clustered are
mutual inverses on conformant clustered names, with no source-reading or code-pinning
assertions (GUIDING_PRINCIPLES P16).
"""

from __future__ import annotations

import unittest

from agent_workflows import artifact_naming


class ArtifactNamingRoundTripTests(unittest.TestCase):
    def test_clustered_build_then_parse(self) -> None:
        # Canonical ipd facet assertion as specified in E-01.
        name = artifact_naming.build_clustered_name(
            date="20260823",
            set_id="myset",
            order=3,
            id6="abc123",
            slug="a-slug",
            artifact_type="ipd",
        )
        self.assertEqual(name, "20260823-myset-03-abc123-a-slug.ipd.md")
        m = artifact_naming.parse_clustered(name)
        self.assertIsNotNone(m)
        assert m is not None
        self.assertEqual(m.group("date"), "20260823")
        self.assertEqual(m.group("set"), "myset")
        self.assertEqual(int(m.group("nn")), 3)
        self.assertEqual(m.group("id6"), "abc123")
        self.assertEqual(m.group("slug"), "a-slug")
        self.assertEqual(m.group("type"), "ipd")

        # Repeat for artifact_type=None and every member of ARTIFACT_TYPE_FACETS via subTest.
        cases = (None, *artifact_naming.ARTIFACT_TYPE_FACETS)
        for facet in cases:
            with self.subTest(artifact_type=facet):
                built = artifact_naming.build_clustered_name(
                    date="20260823",
                    set_id="myset",
                    order=3,
                    id6="abc123",
                    slug="a-slug",
                    artifact_type=facet,
                )
                expected_suffix = f".{facet}.md" if facet else ".md"
                self.assertEqual(
                    built, f"20260823-myset-03-abc123-a-slug{expected_suffix}"
                )
                parsed = artifact_naming.parse_clustered(built)
                self.assertIsNotNone(parsed)
                assert parsed is not None
                self.assertEqual(parsed.group("date"), "20260823")
                self.assertEqual(parsed.group("set"), "myset")
                self.assertEqual(int(parsed.group("nn")), 3)
                self.assertEqual(parsed.group("id6"), "abc123")
                self.assertEqual(parsed.group("slug"), "a-slug")
                self.assertEqual(parsed.group("type"), facet)

    def test_clustered_parse_then_build_is_identity(self) -> None:
        corpus = (
            "20260823-myset-03-abc123-a-slug.ipd.md",
            "20260823-myset-03-abc123-a-slug.md",
            "20260823-my-set-11-zzz999-longer-slug.spec.md",
            "20260101-foo-12-abc123-bar-01-def456-slug.ipd.md",
        )
        for name in corpus:
            with self.subTest(name=name):
                m = artifact_naming.parse_clustered(name)
                self.assertIsNotNone(m, f"expected conformant name to parse: {name}")
                assert m is not None
                if name == "20260101-foo-12-abc123-bar-01-def456-slug.ipd.md":
                    self.assertEqual(m.group("set"), "foo")
                    self.assertEqual(m.group("nn"), "12")
                    self.assertEqual(m.group("slug"), "bar-01-def456-slug")
                rebuilt = artifact_naming.build_clustered_name(
                    date=m.group("date"),
                    set_id=m.group("set"),
                    order=int(m.group("nn")),
                    id6=m.group("id6"),
                    slug=m.group("slug"),
                    artifact_type=m.group("type"),
                )
                self.assertEqual(rebuilt, name)

    def test_build_clustered_name_rejects_unknown_facet(self) -> None:
        with self.assertRaises(ValueError):
            artifact_naming.build_clustered_name(
                date="20260823",
                set_id="myset",
                order=3,
                id6="abc123",
                slug="a-slug",
                artifact_type="ipdd",
            )

    def test_parse_clustered_rejects_unknown_facet(self) -> None:
        result = artifact_naming.parse_clustered(
            "20260823-myset-03-abc123-a-slug.ipdd.md"
        )
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()


def test_three_digit_order_round_trips_and_two_digit_names_are_unchanged() -> None:
    """ORDER WIDTH (maintainer ruling 2026-11-09): NN is two or three digits.

    A Set past Order 99 gets a three-digit name that parses back to the same fields; every two-digit
    name keeps both its spelling and its parse, including a set id that itself contains digits.
    """
    from agent_workflows import artifact_naming as n

    name = n.build_clustered_name(
        date="20261109",
        set_id="metastore",
        order=100,
        id6="19bix-maw70",
        slug="x",
        artifact_type="ipd",
    )
    assert name == "20261109-metastore-100-19bix-maw70-x.ipd.md"
    m = n.parse_clustered(name)
    assert m and (m.group("set"), m.group("nn"), m.group("id6")) == (
        "metastore",
        "100",
        "19bix-maw70",
    )

    assert (
        n.build_clustered_name(
            date="20261109",
            set_id="s",
            order=7,
            id6="abc123",
            slug="x",
            artifact_type="ipd",
        )
        == "20261109-s-07-abc123-x.ipd.md"
    )
    m2 = n.parse_clustered("20261109-a-1-12-abc123-x.ipd.md")
    assert m2 and (m2.group("set"), m2.group("nn")) == ("a-1", "12")
    m3 = n.parse_clustered("20260101-foo-12-abc123-bar-01-def456-slug.ipd.md")
    assert m3 and (m3.group("set"), m3.group("nn"), m3.group("id6")) == (
        "foo",
        "12",
        "abc123",
    )
    assert n.parse_clustered("20261109-s-1000-abc123-x.ipd.md") is None


def test_board_and_run_viewer_read_three_digit_order_names() -> None:
    """The attention board and the run viewer keep private copies of the clustered-name grammar; a
    plan with Order 100+ must show its real Set, Order and id6 there too (regression: SetID showed
    the whole filename and Order showed `-` for every Order-100+ plan)."""
    from agent_workflows import attention, run_viewer

    path = ".aw/records/plans/pending/20261109-metastore-100-19bix-maw70-build-the-marker.ipd.md"
    item = attention.Item(
        id="19bix-maw70",
        path=path,
        tree="plans",
        native_status="to-review",
        attention_class="ready",
        gate=None,
        last_history_at=None,
    )
    assert attention._extract_identity_parts(item) == (
        "20261109",
        "metastore",
        "100",
        "19bix-maw70",
    )
    assert attention._identity_stem(path) == "20261109-metastore-100-19bix-maw70"
    assert run_viewer.extract_identity_parts(path=path)[1:] == (
        "metastore",
        "100",
        "19bix-maw70",
    )
    two = path.replace("-100-", "-07-")
    assert attention._identity_stem(two) == "20261109-metastore-07-19bix-maw70"


def test_legacy_timestamp_and_dated_slug_fold_dots_only_for_known_facets() -> None:
    """Dot-containing legacy slugs fold earlier dots into slug iff the final facet is in ARTIFACT_TYPE_FACETS."""
    ts_cases = [
        (
            "20260710-1800-00-contracts-review-prompt-generator.execute.prompt.md",
            "contracts-review-prompt-generator.execute",
            "prompt",
        ),
        (
            "20260710-1800-00-foo.v2.1.ipd.md",
            "foo.v2.1",
            "ipd",
        ),
        (
            "20260710-1800-00-foo.ipd.prompt.md",
            "foo.ipd",
            "prompt",
        ),
        (
            "20260710-1800-00-simple-slug.md",
            "simple-slug",
            None,
        ),
        (
            "20260802-1200-01-weird.bogus.md",
            "weird",
            "bogus",
        ),
        (
            "20260722-1547-01-not-research.reference.md",
            "not-research",
            "reference",
        ),
        (
            "20260721-0900-02-study-report.opus47.research-report.md",
            "study-report",
            "opus47.research-report",
        ),
    ]
    for name, expected_slug, expected_facet in ts_cases:
        m = artifact_naming.parse_legacy_timestamp(name)
        assert m is not None, f"expected legacy timestamp match for {name}"
        assert m.group("slug") == expected_slug, name
        assert m.group("facet") == expected_facet, name

    dated_cases = [
        (
            "20260710-contracts-review-prompt-generator.execute.prompt.md",
            "contracts-review-prompt-generator.execute",
            "prompt",
        ),
        (
            "20260710-foo.v2.1.ipd.md",
            "foo.v2.1",
            "ipd",
        ),
        (
            "20260710-simple-slug.md",
            "simple-slug",
            None,
        ),
        (
            "20260710-weird.bogus.md",
            "weird",
            "bogus",
        ),
        (
            "20260721-study-report.opus47.research-report.md",
            "study-report",
            "opus47.research-report",
        ),
    ]
    for name, expected_slug, expected_facet in dated_cases:
        m = artifact_naming._DATED_SLUG_FACET_RE.match(name)
        assert m is not None, f"expected dated-slug match for {name}"
        assert m.group("slug") == expected_slug, name
        assert m.group("facet") == expected_facet, name

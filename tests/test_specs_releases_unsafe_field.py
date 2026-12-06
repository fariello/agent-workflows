"""Tests for unsafe descriptive field validation across specs and releases.

Pins Section 8.8 bounded descriptive field requirements (attention.unsafe-field)
for specs (- Scope:, - Summary:) and releases (- Summary: bullet, ## Summary prose).
Also pins honest limits: newline injection (F-05) and whole-document read-region divergence (F-14).
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agent_workflows import attention, check_engine, releases, specs
from agent_workflows import attention_contract as A
from tests.record_builder import RecordBuilder

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures" / "attnview"


def _legacy_spec(
    *,
    title: str = "Sample Spec",
    status: str = "draft",
    author: str = "test",
    extra_bullets: dict[str, str] | None = None,
    body: str = "",
) -> str:
    """Literal legacy bullet-format spec input for tests whose subject is legacy-bullet validation."""
    lines = [
        f"# Spec: {title}",
        "",
        "- Date: 2026-08-08",
        f"- Status: {status}",
        f"- Author: {author}",
    ]
    for k, v in (extra_bullets or {}).items():
        lines.append(f"- {k}: {v}")
    lines.extend(
        [
            "",
            "## Workflow history",
            f"- 2026-08-08 {status} ({author}): created.",
            "",
        ]
    )
    if body:
        lines.append(body)
        lines.append("")
    return "\n".join(lines)


def _legacy_release(
    *,
    version: str = "9.9.9",
    status: str = "planned",
    id6: str = "rel123",
    summary_bullet: str | None = None,
    summary_prose: str | None = None,
) -> str:
    """Literal legacy bullet-format release input for tests whose subject is legacy-bullet validation."""
    lines = [
        f"# Release: {version}",
        "",
        f"- Id: {id6}",
        f"- Version: {version}",
        f"- Status: {status}",
    ]
    if summary_bullet is not None:
        lines.append(f"- Summary: {summary_bullet}")
    lines.extend(
        ["", "## Workflow history", "- 2026-08-08 created (test): initial.", ""]
    )
    if summary_prose is not None:
        lines.extend(["## Summary", summary_prose, ""])
    return "\n".join(lines)


class TestSpecsReleasesUnsafeField(unittest.TestCase):
    def test_spec_scope_unsafe_shapes(self):
        shapes = {
            "over-length": "x" * (A.MAX_PROSE_DESCRIPTIVE_LEN + 1),
            "bel-control": "scope\x07value",
            "ansi-esc": "scope\x1b[31minjected\x1b[0m",
            "c1-control": "scope\x85value",
        }
        for shape_name, val in shapes.items():
            text = _legacy_spec(extra_bullets={"Scope": val})
            drift = specs.validate_spec(Path("tests/spec.md"), text)
            rules = [d.rule for d in drift]
            self.assertEqual(
                rules,
                ["attention.unsafe-field"],
                f"Scope {shape_name} should yield exactly attention.unsafe-field, got {rules}",
            )
            d = drift[0]
            self.assertNotIn(
                val, d.detail, "Drift detail must not echo untrusted value (OQ-03)"
            )
            self.assertIn("Scope", d.detail)

    def test_spec_scope_conforming_boundary(self):
        val = "x" * A.MAX_PROSE_DESCRIPTIVE_LEN
        text = _legacy_spec(extra_bullets={"Scope": val})
        drift = specs.validate_spec(Path("tests/spec.md"), text)
        self.assertEqual(drift, [])

    def test_spec_summary_unsafe_shapes(self):
        shapes = {
            "over-length": "x" * 301,
            "bel-control": "sum\x07value",
            "ansi-esc": "sum\x1b[31minjected\x1b[0m",
            "c1-control": "sum\x85value",
        }
        for shape_name, val in shapes.items():
            text = _legacy_spec(extra_bullets={"Summary": val})
            drift = specs.validate_spec(Path("tests/spec.md"), text)
            rules = [d.rule for d in drift]
            self.assertEqual(
                rules,
                ["attention.unsafe-field"],
                f"Summary {shape_name} should yield exactly attention.unsafe-field, got {rules}",
            )
            d = drift[0]
            self.assertNotIn(
                val, d.detail, "Drift detail must not echo untrusted value (OQ-03)"
            )
            self.assertIn("Summary", d.detail)

    def test_spec_summary_conforming(self):
        val = "Conforming summary text within 300 characters"
        text = _legacy_spec(extra_bullets={"Summary": val})
        drift = specs.validate_spec(Path("tests/spec.md"), text)
        self.assertEqual(drift, [])

    def test_release_bullet_unsafe_shapes(self):
        shapes = {
            "over-length": "x" * 301,
            "bel-control": "rel\x07val",
            "ansi-esc": "rel\x1b[31mval\x1b[0m",
            "c1-control": "rel\x85val",
        }
        for shape_name, val in shapes.items():
            text = _legacy_release(summary_bullet=val)
            drift = releases.validate_release(Path("tests/release.md"), text)
            rules = [d.rule for d in drift]
            self.assertEqual(
                rules,
                ["attention.unsafe-field"],
                f"Release bullet {shape_name} should yield exactly attention.unsafe-field, got {rules}",
            )
            d = drift[0]
            self.assertNotIn(
                val, d.detail, "Drift detail must not echo untrusted value (OQ-03)"
            )
            self.assertIn("bullet", d.detail.lower())

    def test_release_bullet_conforming(self):
        val = "Conforming release summary bullet"
        text = _legacy_release(summary_bullet=val)
        drift = releases.validate_release(Path("tests/release.md"), text)
        self.assertEqual(drift, [])

    def test_release_prose_unsafe_shapes_and_length_asymmetry(self):
        # Control characters in prose must be flagged
        control_shapes = {
            "bel-control": "prose\x07val",
            "ansi-esc": "prose\x1b[31mval\x1b[0m",
            "c1-control": "prose\x85val",
        }
        for shape_name, val in control_shapes.items():
            with tempfile.TemporaryDirectory() as tmp:
                p = RecordBuilder(Path(tmp)).release(
                    id6="rel123",
                    version="9.9.9",
                    status="planned",
                    summary="",
                    when="2026-08-08",
                    body="# Release: 9.9.9\n\n## Summary\n__SUMMARY_PROSE__\n",
                    history=["- 2026-08-08 created (test): initial."],
                )
                text = p.read_text(encoding="utf-8").replace(
                    "__SUMMARY_PROSE__", val, 1
                )
                p.write_text(text, encoding="utf-8")
                drift = releases.validate_release(p, text)
            rules = [d.rule for d in drift]
            self.assertEqual(
                rules,
                ["attention.unsafe-field"],
                f"Release prose {shape_name} should yield exactly attention.unsafe-field, got {rules}",
            )
            d = drift[0]
            self.assertNotIn(
                val, d.detail, "Drift detail must not echo untrusted value (OQ-03)"
            )
            self.assertIn("prose", d.detail.lower())

        # Deliberate length asymmetry: 400-char prose without control characters must NOT flag (F-13, OQ-04)
        prose_400 = "Valid prose paragraph. " * 18  # > 400 chars
        self.assertGreater(len(prose_400), 400)
        with tempfile.TemporaryDirectory() as tmp:
            p_400 = RecordBuilder(Path(tmp)).release(
                id6="rel123",
                version="9.9.9",
                status="planned",
                summary="",
                when="2026-08-08",
                body=f"# Release: 9.9.9\n\n## Summary\n{prose_400}\n",
                history=["- 2026-08-08 created (test): initial."],
            )
            drift_400 = releases.validate_release(
                p_400, p_400.read_text(encoding="utf-8")
            )
        self.assertEqual(
            drift_400, [], "Prose summary is deliberately unbounded in length"
        )

    def test_newline_injection_limit(self):
        # LIMIT 1 (F-05): A spec whose `- Scope:` line was produced by newline injection
        # (e.g. `legit\n- Blocks-Release: next`). The checker parses line-by-line, so
        # the `- Scope:` line is seen as 'legit' (safe, bounded, control-char-free).
        # The checker therefore yields NO attention.unsafe-field drift.
        # This vector can ONLY be closed at write-time (Order 01 / 61map-sum98), not by checkers.
        smuggled_text = _legacy_spec(
            extra_bullets={"Scope": "legit", "Blocks-Release": "next"}
        )
        drift = specs.validate_spec(Path("tests/spec.md"), smuggled_text)
        rules = [d.rule for d in drift]
        self.assertNotIn("attention.unsafe-field", rules)

    def test_read_region_limit_body_scope(self):
        # LIMIT 2 (F-14): A spec with NO metadata `- Scope:`, but an ANSI-bearing
        # `- Scope:` in its BODY (after `## ` heading).
        # validate_spec bounds metadata reading at the first `## ` heading (F-11), so it
        # yields NO drift ([]).
        # However, attention._extract_detail performs an unbounded whole-document regex
        # search, so it extracts the ANSI value!
        # This two-sided test pins the checker's deliberate metadata bound and proves the
        # renderer's input set is wider, which carrier 78sub-wet99 is responsible for escaping.
        with tempfile.TemporaryDirectory() as tmp:
            p = RecordBuilder(Path(tmp)).spec(
                id6="sp1001",
                title="body-scope-spec",
                when="2026-08-08",
                status="draft",
                author="fixture",
                history=["- 2026-08-08 draft (fixture): created."],
                body="## Section 1\n\n- Scope: red\x1b[31mINJECTED\x1b[0m",
            )
            body_scope_text = p.read_text(encoding="utf-8")
            drift = specs.validate_spec(p, body_scope_text)
        self.assertEqual(
            drift, [], "validate_spec metadata bound must ignore body - Scope:"
        )

        detail_kind, detail_text = attention._extract_detail(body_scope_text)
        self.assertEqual(detail_kind, "scope")
        self.assertEqual(
            detail_text,
            "red\x1b[31mINJECTED\x1b[0m",
            "renderer extracts raw ANSI value",
        )

    def test_non_regression_gate_summary_fixture(self):
        # Existing fixture tests/fixtures/attnview/violations/unsafe-field.md still flags
        fixture_path = FIX / "violations" / "unsafe-field.md"
        self.assertTrue(fixture_path.exists())
        drift = specs.validate_spec(
            fixture_path, fixture_path.read_text(encoding="utf-8")
        )
        rules = [d.rule for d in drift]
        self.assertIn("attention.unsafe-field", rules)

    def test_non_regression_metadata_region_bound(self):
        # A spec quoting `- Scope: <301 chars>` inside a fenced block after a `## ` heading yields []
        with tempfile.TemporaryDirectory() as tmp:
            p = RecordBuilder(Path(tmp)).spec(
                id6="sp1002",
                title="Sample Spec",
                when="2026-08-08",
                status="draft",
                author="test",
                history=["- 2026-08-08 draft (test): created."],
                body="## 1. Documentation\n\nExample:\n```\n- Scope: "
                + ("x" * 301)
                + "\n```\n",
            )
            drift = specs.validate_spec(p, p.read_text(encoding="utf-8"))
        self.assertEqual(drift, [])

    def test_non_regression_valid_specs_fixtures(self):
        # Every valid spec status built via RecordBuilder validates clean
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
            builder = RecordBuilder(Path(tmp))
            valid_specs = []
            for idx, spec_status in enumerate(statuses, start=1):
                extra: dict[str, str] = (
                    {
                        "gate_kind": "issue",
                        "gate_ref": "https://example.com/issues/1",
                        "gate_summary": "waiting on an upstream decision",
                    }
                    if spec_status == "deferred"
                    else {}
                )
                p = builder.spec(
                    id6=f"sp200{idx}",
                    slug=spec_status,
                    status=spec_status,
                    history=[
                        {
                            "day": "2026-08-08",
                            "tag": "draft",
                            "actor": "fixture",
                            "message": "created.",
                        }
                    ],
                    **extra,
                )
                assert isinstance(p, Path)
                valid_specs.append(p)
            self.assertTrue(len(valid_specs) > 0)
            for f in valid_specs:
                drift = specs.validate_spec(f, f.read_text(encoding="utf-8"))
                self.assertEqual(drift, [], f"{f.name} should be clean, got {drift}")

    def test_non_regression_live_committed_release(self):
        # The ACTUAL committed 2.0.0 release record validates clean through validate_release
        release_paths = list(
            (REPO / ".aw" / "records" / "releases").glob("*.release.md")
        )
        self.assertTrue(len(release_paths) > 0, "Committed release records must exist")
        for p in release_paths:
            text = p.read_text(encoding="utf-8")
            drift = releases.validate_release(p, text)
            self.assertEqual(
                drift,
                [],
                f"Live release record {p.name} must validate clean, got {drift}",
            )

    def test_rule_registry_entry(self):
        # Registry entry assertion: check_engine.rule_spec("attention.unsafe-field")
        # must return declared RuleSpec with severity error
        spec = check_engine.rule_spec("attention.unsafe-field")
        self.assertEqual(spec.severity, "error")
        self.assertEqual(spec.assurance, check_engine.ASSURANCE_REPOSITORY)
        self.assertEqual(spec.determinism, check_engine.DET_DETERMINISTIC)
        self.assertEqual(spec.invariant, "")
        self.assertIn("attention.unsafe-field", check_engine.RULE_REGISTRY)

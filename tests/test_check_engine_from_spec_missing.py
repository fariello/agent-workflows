"""Tests for IPD 40qad-ked18: Flag a plan that cites a spec id6 without carrying From-Spec,
and ship the --from-spec setter that fixes it.

Verifies:
1. parse_cited_spec_ids:
   - cited in - Concern:
   - cited in - Scope:
   - cited in - Scope-Paths:
   - cited ONLY on a CONTINUATION line of one of those bullets (F-12)
   - cited ONLY in a ## Findings body row (must return [])
   - a six-letter word that is not a known spec id (must return [])
   - the same id cited on two bullets (dedupes)
2. the From-Spec value write through artifact_meta:
   - inserts after - Status:
   - idempotent under a second call
   - removes on '-' or None
   - falls back to after - Id: when no - Status: exists
   - REPLACES rather than duplicates a pre-existing empty-valued - From-Spec: line (F-11)
3. check_plan_spec_link_missing:
   - pending plan citing known spec with no edge (1 info finding naming plan and spec)
   - same plan carrying the edge (0 findings)
   - same carrying - From-Spec: - or none (0 findings, explicit answer; IPD 42tuz-wuf50)
   - same file under executed/ (0 findings)
   - plan citing no known spec (0 findings)
   - empty known-spec-id union (returns [], fail-safe)
4. Exit-code control:
   - repository whose only finding is this rule exits 0 through drift_exit_code
5. Observability (F-10 regression guard):
   - reports finding on a repository with nothing staged
6. aw ipd set --from-spec CLI:
   - writes the bullet
   - refuses an unresolvable id6 with nonzero exit naming it
   - clears on '-'
   - replaces pre-existing empty-valued line without duplication
7. Single dispatch & fail isolation:
   - reached by check_content('plans')
   - fail-isolated if detector raises
"""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from agent_workflows import artifact_core as _core
from agent_workflows import check_engine
from typing import Optional

from agent_workflows import artifact_meta
from tests.record_builder import RecordBuilder, assert_field, assert_no_field


def _set_from_spec_log(repo: Path, plan_id6: str, value: Optional[str]) -> None:
    """Apply a From-Spec set (or, for '-'/None, an unset) on a log-backed plan."""
    event = (
        {"op": "unset", "fields": ["from_spec"]}
        if value in (None, "-")
        else {"op": "set", "fields": {"from_spec": value}}
    )
    artifact_meta.append(
        plan_id6,
        [event],
        actor={"tool": "aw set"},
        project_context=artifact_meta.legacy_context(repo),
    )


def _create_minimal_repo(root: Path) -> Path:
    """Create minimal directory structure for check_engine tests."""
    for p in (
        root / ".aw" / "records" / "plans" / "pending",
        root / ".aw" / "records" / "plans" / "executed",
        root / ".aw" / "records" / "specs" / "approved",
    ):
        p.mkdir(parents=True, exist_ok=True)
    return root


def _create_spec(
    repo: Path,
    spec_id6: str,
    title: str = "Test Spec",
) -> Path:
    return RecordBuilder(repo).spec(
        title=title,
        id6=spec_id6,
        status="approved",
        disposition="approved",
        when="2026-09-01",
        set=spec_id6,
        order=1,
        slug="test",
        body="## Acceptance criteria\n\n- **A1** First criterion",
    )


def _create_plan(
    repo: Path,
    plan_id6: str,
    *,
    subfolder: str = "pending",
    concern: str = "General concern",
    scope: str = "General scope",
    scope_paths: str = "agent_workflows/foo.py",
    from_spec: str | None = None,
    status: str = "to-review",
) -> Path:
    raw_fields: dict[str, object] = {}
    extra: dict[str, str] = {}
    if from_spec is not None:
        if from_spec in ("-", "", "none", "unresolved", '"none"', "None"):
            raw_fields["From-Spec"] = from_spec
        else:
            extra["from_spec"] = from_spec
    body = (
        f"## Concern\n\n{concern}\n\n"
        f"## Scope\n\n{scope}\n\n"
        "## Goal\n\nTest goal.\n"
    )
    return RecordBuilder(repo).plan(
        id6=plan_id6,
        title=f"Test {plan_id6}",
        status=status,
        disposition=subfolder,
        set="testset",
        order=1,
        when="2026-09-28",
        slug="test",
        scope_paths=scope_paths,
        item_dependencies="none",
        history=[f"- 2026-09-28 to-review (test): status set to {status}"],
        body=body,
        raw_fields=raw_fields or None,
        **extra,
    )


class TestParseCitedSpecIds(unittest.TestCase):
    """E-03 / V-03: parse_cited_spec_ids pure function tests."""

    def test_cited_in_concern(self) -> None:
        text = "# Plan\n- Concern: Addresses spec 62zek-fof27 for plan linkage\n- Scope: None\n"
        self.assertEqual(
            check_engine.parse_cited_spec_ids(text, {"62zek-fof27"}), ["62zek-fof27"]
        )

    def test_cited_in_scope(self) -> None:
        text = "# Plan\n- Concern: None\n- Scope: Implements 62zek-fof27 completely\n"
        self.assertEqual(
            check_engine.parse_cited_spec_ids(text, {"62zek-fof27"}), ["62zek-fof27"]
        )

    def test_cited_in_scope_paths(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            plan_path = _create_plan(
                repo,
                "40qad-ked18",
                concern="None",
                scope="None",
                scope_paths=".aw/records/specs/20260901-62zek-fof27-01-62zek-fof27-test.spec.md",
            )
            state = artifact_meta.read(
                "40qad-ked18", project_context=artifact_meta.legacy_context(repo)
            )
            text = plan_path.read_text(encoding="utf-8")
            self.assertEqual(
                check_engine.parse_cited_spec_ids(text, {"62zek-fof27"}, state=state),
                ["62zek-fof27"],
            )

    def test_cited_only_on_continuation_line(self) -> None:
        text = (
            "# Plan\n"
            "- Concern: Initial line of concern\n"
            "  continuation line citing 62zek-fof27 here\n"
            "- Scope: None\n"
        )
        self.assertEqual(
            check_engine.parse_cited_spec_ids(text, {"62zek-fof27"}), ["62zek-fof27"]
        )

    def test_cited_only_in_findings_body_row(self) -> None:
        text = RecordBuilder().plan(
            status="to-review",
            scope_paths="agent_workflows/foo.py",
            body="## Findings\n| F-01 | 62zek-fof27 | Body row mentioning spec |",
            raw_fields={"Concern": "Clean concern", "Scope": "Clean scope"},
            text_only=True,
        )
        self.assertEqual(check_engine.parse_cited_spec_ids(text, {"62zek-fof27"}), [])

    def test_unknown_six_letter_word(self) -> None:
        text = "# Plan\n- Concern: This is a silent plan\n- Scope: None\n"
        # 'silent' is 6 characters [0-9a-z]{6}, but not in known_spec_ids
        self.assertEqual(check_engine.parse_cited_spec_ids(text, {"62zek-fof27"}), [])

    def test_deduplication_across_bullets(self) -> None:
        text = RecordBuilder().plan(
            scope_paths="foo.py",
            raw_fields={
                "Concern": "Addresses 62zek-fof27",
                "Scope": "Also implements 62zek-fof27",
            },
            text_only=True,
        )
        self.assertEqual(
            check_engine.parse_cited_spec_ids(text, {"62zek-fof27"}), ["62zek-fof27"]
        )

    def test_empty_known_specs(self) -> None:
        text = "# Plan\n- Concern: Addresses 62zek-fof27\n"
        self.assertEqual(check_engine.parse_cited_spec_ids(text, set()), [])


class TestSetFromSpecLine(unittest.TestCase):
    """E-01 / V-01: From-Spec value write tests through artifact_meta."""

    def test_idempotence(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            plan_path = _create_plan(repo, "40qad-ked18", status="approved")
            _set_from_spec_log(repo, "40qad-ked18", "62zek-fof27")
            assert_field(plan_path, "from_spec", "62zek-fof27")
            _set_from_spec_log(repo, "40qad-ked18", "62zek-fof27")
            assert_field(plan_path, "from_spec", "62zek-fof27")

    def test_remove_with_dash(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            plan_path = _create_plan(
                repo, "40qad-ked18", status="approved", from_spec="62zek-fof27"
            )
            assert_field(plan_path, "from_spec", "62zek-fof27")
            _set_from_spec_log(repo, "40qad-ked18", "-")
            assert_no_field(plan_path, "from_spec")

    def test_remove_with_none(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            plan_path = _create_plan(
                repo, "40qad-ked18", status="approved", from_spec="62zek-fof27"
            )
            assert_field(plan_path, "from_spec", "62zek-fof27")
            _set_from_spec_log(repo, "40qad-ked18", None)
            assert_no_field(plan_path, "from_spec")

    def test_replace_preexisting_empty_value(self) -> None:
        """F-11 regression guard: an empty from_spec field is cleanly replaced."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            plan_path = _create_plan(
                repo, "40qad-ked18", status="approved", from_spec=""
            )
            _set_from_spec_log(repo, "40qad-ked18", "62zek-fof27")
            assert_field(plan_path, "from_spec", "62zek-fof27")


class TestCheckPlanSpecLinkMissing(unittest.TestCase):
    """E-04 / V-04: check_plan_spec_link_missing detector tests."""

    def test_pending_plan_missing_edge(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Flag plans citing spec 62zek-fof27 without link",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 1)
            d = drifts[0]
            self.assertEqual(d.rule, "check.plan-spec-link-missing")
            self.assertEqual(d.severity, "info")
            self.assertIn("62zek-fof27", d.detail)
            self.assertIn("62zek-fof27", d.observed)
            self.assertIn("aw ipd set 40qad-ked18 --from-spec 62zek-fof27", d.recovery)

    def test_plan_carrying_edge(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Flag plans citing spec 62zek-fof27 without link",
                from_spec="62zek-fof27",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 0)

    def test_plan_carrying_absent_sentinel(self) -> None:
        """IPD 42tuz-wuf50: a written '- From-Spec: -' is an explicit answer and yields no finding."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Flag plans citing spec 62zek-fof27 without link",
                from_spec="-",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 0)

    def test_plan_carrying_from_spec_none(self) -> None:
        """IPD 42tuz-wuf50: a written '- From-Spec: none' is an explicit answer (silent)."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Flag plans citing spec 62zek-fof27 without link",
                from_spec="none",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 0)

    def test_plan_carrying_from_spec_unresolved(self) -> None:
        """IPD 42tuz-wuf50: '- From-Spec: unresolved' is a scaffold placeholder, not an answer (fires)."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Flag plans citing spec 62zek-fof27 without link",
                from_spec="unresolved",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule, "check.plan-spec-link-missing")

    def test_plan_carrying_empty_from_spec(self) -> None:
        """IPD 42tuz-wuf50: an empty '- From-Spec:' is unanswered (fires)."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Flag plans citing spec 62zek-fof27 without link",
                from_spec="",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule, "check.plan-spec-link-missing")

    def test_plan_editing_cited_spec_exempt(self) -> None:
        """IPD 42tuz-wuf50: plan declaring an edit of the cited spec in Scope-Paths is exempt (silent)."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            spec_path = _create_spec(repo, "62zek-fof27")
            spec_rel = spec_path.relative_to(repo).as_posix()
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Amends spec 62zek-fof27",
                scope_paths=spec_rel,
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 0)

    def test_plan_partial_spec_edit(self) -> None:
        """IPD 42tuz-wuf50: plan citing two specs but editing only one reports only the other spec."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            spec1_path = _create_spec(repo, "62zek-fof27")
            _create_spec(repo, "90noc-joc23")
            spec1_rel = spec1_path.relative_to(repo).as_posix()
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Amends spec 62zek-fof27 and mentions 90noc-joc23",
                scope_paths=spec1_rel,
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 1)
            d = drifts[0]
            self.assertIn("90noc-joc23", d.detail)
            self.assertNotIn("62zek-fof27", d.detail)
            self.assertIn("90noc-joc23", d.observed)
            self.assertNotIn("62zek-fof27", d.observed)
            self.assertIn("90noc-joc23", d.recovery)
            self.assertNotIn("62zek-fof27", d.recovery)

    def test_plan_with_unrelated_scope_paths(self) -> None:
        """IPD 42tuz-wuf50: plan citing a spec with unrelated Scope-Paths entry still fires."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Mentions spec 62zek-fof27",
                scope_paths="agent_workflows/foo.py",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 1)
            self.assertIn("62zek-fof27", drifts[0].detail)

    def test_plan_with_directory_scope_paths_fires(self) -> None:
        """IPD 42tuz-wuf50: directory Scope-Paths entry (.aw/records/specs/approved/) does not exempt (fires)."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Mentions spec 62zek-fof27",
                scope_paths=".aw/records/specs/approved/",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 1)
            self.assertIn("62zek-fof27", drifts[0].detail)

    def test_plan_editing_cited_spec_with_status_agnostic_glob_exempt(self) -> None:
        """IPD 22dor-bav40 (a): status-agnostic double-star glob targeting cited spec in Concern is exempt."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            spec_path = _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Amends spec 62zek-fof27",
                scope_paths=f".aw/records/specs/**/{spec_path.name}",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(drifts, [])

    def test_plan_citing_spec_only_via_status_agnostic_glob_in_scope_paths_exempt(
        self,
    ) -> None:
        """IPD 22dor-bav40 (b): status-agnostic double-star glob cited only via Scope-Paths is exempt."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            spec_path = _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Updates matcher behavior without naming a spec",
                scope="Updates check engine and documentation",
                scope_paths=(
                    f"agent_workflows/check_engine.py, "
                    f".aw/records/specs/**/{spec_path.name}"
                ),
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(drifts, [])

    def test_plan_editing_flat_spec_with_status_agnostic_glob_exempt(self) -> None:
        """IPD 22dor-bav40 (c): status-agnostic double-star glob matches a flat spec (zero-segment **)."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            spec_name = "20260901-62zek-fof27-01-62zek-fof27-test.spec.md"
            spec_dest = repo / ".aw" / "records" / "specs" / spec_name
            artifact_meta.create(
                "62zek-fof27",
                "spec",
                {
                    "status": "approved",
                    "author": "test",
                    "title": "Flat Spec",
                    "set": "62zek-fof27",
                    "order": 1,
                },
                "# Spec: Flat Spec\n\n## Acceptance criteria\n\n- **A1** First criterion\n",
                destination=spec_dest,
                project_context=artifact_meta.legacy_context(repo),
            )
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Amends flat spec 62zek-fof27",
                scope_paths=f".aw/records/specs/**/{spec_name}",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(drifts, [])

    def test_plan_editing_cited_spec_with_single_segment_wildcard_exempt(self) -> None:
        """IPD 22dor-bav40 (d): single-segment status wildcard targeting cited spec is exempt."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            spec_path = _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Amends spec 62zek-fof27",
                scope_paths=f".aw/records/specs/*/{spec_path.name}",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(drifts, [])

    def test_plan_editing_cited_spec_with_id_targeted_filename_glob_exempt(
        self,
    ) -> None:
        """IPD 22dor-bav40 (e): ID-targeted filename glob matching cited spec is exempt."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Amends spec 62zek-fof27",
                scope_paths=".aw/records/specs/**/*62zek-fof27*.spec.md",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(drifts, [])

    def test_plan_partial_spec_edit_with_status_agnostic_glob(self) -> None:
        """IPD 22dor-bav40 (f): status-agnostic glob for one of two cited specs reports only the unedited spec."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            spec1_path = _create_spec(repo, "62zek-fof27")
            _create_spec(repo, "90noc-joc23")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Amends spec 62zek-fof27 and references 90noc-joc23",
                scope_paths=f".aw/records/specs/**/{spec1_path.name}",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 1)
            d = drifts[0]
            self.assertEqual(d.rule, "check.plan-spec-link-missing")
            self.assertIn("90noc-joc23", d.detail)
            self.assertNotIn("62zek-fof27", d.detail)
            self.assertIn("90noc-joc23", d.observed)
            self.assertNotIn("62zek-fof27", d.observed)
            self.assertIn("90noc-joc23", d.recovery)
            self.assertNotIn("62zek-fof27", d.recovery)

    def test_plan_with_status_agnostic_glob_for_different_spec_fires(self) -> None:
        """IPD 22dor-bav40 (g): status-agnostic glob targeting another spec still reports the cited spec."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            other_spec_path = _create_spec(repo, "90noc-joc23")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Mentions spec 62zek-fof27",
                scope_paths=f".aw/records/specs/**/{other_spec_path.name}",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 1)
            d = drifts[0]
            self.assertEqual(d.rule, "check.plan-spec-link-missing")
            self.assertIn("62zek-fof27", d.detail)
            self.assertNotIn("90noc-joc23", d.detail)

    def test_plan_with_broad_directory_globs_or_bare_prefix_fires(self) -> None:
        """IPD 22dor-bav40 (h): broad directory globs and bare directory prefixes do not exempt."""
        for broad_pattern in (
            ".aw/records/specs/**",
            ".aw/records/specs/approved/**",
            ".aw/records/specs/approved",
        ):
            with self.subTest(scope_paths=broad_pattern):
                with TemporaryDirectory() as tmp:
                    repo = _create_minimal_repo(Path(tmp))
                    _create_spec(repo, "62zek-fof27")
                    _create_plan(
                        repo,
                        "40qad-ked18",
                        concern="Mentions spec 62zek-fof27",
                        scope_paths=broad_pattern,
                    )
                    drifts = check_engine.check_plan_spec_link_missing(repo)
                    self.assertEqual(len(drifts), 1)
                    self.assertEqual(drifts[0].rule, "check.plan-spec-link-missing")
                    self.assertIn("62zek-fof27", drifts[0].detail)

    def test_plan_with_catch_all_filename_globs_fires(self) -> None:
        """IPD 22dor-bav40 (i): catch-all filename globs do not exempt cited specs."""
        for catch_all in (
            ".aw/records/specs/**/*.spec.md",
            ".aw/records/specs/*/*.spec.md",
        ):
            with self.subTest(scope_paths=catch_all):
                with TemporaryDirectory() as tmp:
                    repo = _create_minimal_repo(Path(tmp))
                    _create_spec(repo, "62zek-fof27")
                    _create_plan(
                        repo,
                        "40qad-ked18",
                        concern="Mentions spec 62zek-fof27",
                        scope_paths=catch_all,
                    )
                    drifts = check_engine.check_plan_spec_link_missing(repo)
                    self.assertEqual(len(drifts), 1)
                    self.assertEqual(drifts[0].rule, "check.plan-spec-link-missing")
                    self.assertIn("62zek-fof27", drifts[0].detail)

    def test_plan_carrying_quoted_none_or_uppercase_none(self) -> None:
        """IPD 42tuz-wuf50: quoted 'none' and uppercase 'None' are normalized and silent."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            # Quoted "none"
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Flag plans citing spec 62zek-fof27 without link",
                from_spec='"none"',
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 0)

            # Uppercase None
            p = (
                repo
                / ".aw"
                / "records"
                / "plans"
                / "pending"
                / "20260928-testset-01-40qad-ked18-test.ipd.md"
            )
            p.unlink()
            (repo / ".aw" / "records" / "meta" / "40qad-ked18.jsonl").unlink()
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Flag plans citing spec 62zek-fof27 without link",
                from_spec="None",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 0)

    def test_finding_recovery_and_required_names_all_three_answers(self) -> None:
        """IPD 42tuz-wuf50: finding recovery and required text name link, none sentinel, and Scope-Paths."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Flag plans citing spec 62zek-fof27 without link",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 1)
            d = drifts[0]
            # Link option
            self.assertIn("aw ipd set 40qad-ked18 --from-spec 62zek-fof27", d.recovery)
            # Explicit none hand-edit option
            self.assertIn("- From-Spec: none", d.recovery)
            self.assertIn("hand", d.recovery)
            # Scope-Paths spec edit option
            self.assertIn("Scope-Paths", d.recovery)

            # Required field also reflects options
            self.assertIn("- From-Spec: 62zek-fof27", d.required)
            self.assertIn("- From-Spec: none", d.required)
            self.assertIn("Scope-Paths", d.required)

    def test_plan_in_executed_dir_exempt(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                subfolder="executed",
                concern="Flag plans citing spec 62zek-fof27 without link",
                status="executed",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 0)

    def test_plan_citing_no_known_spec(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="No spec citation here at all",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 0)

    def test_empty_known_specs_fail_safe(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            # No specs created
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Cites 62zek-fof27 but no specs exist anywhere",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 0)

    def test_exit_code_control(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Cites 62zek-fof27",
            )
            drifts = check_engine.check_plan_spec_link_missing(repo)
            self.assertEqual(len(drifts), 1)
            self.assertEqual(_core.drift_exit_code(drifts), 0)

    def test_observability_nothing_staged(self) -> None:
        """F-10 regression guard: rule reports on a clean working tree with nothing staged."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Cites 62zek-fof27",
            )
            # Working tree has untracked/unstaged changes, nothing staged
            drifts = check_engine.check_plan_spec_link_missing(
                repo, include_untracked=True
            )
            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule, "check.plan-spec-link-missing")


class TestDispatchAndFailIsolation(unittest.TestCase):
    """E-05 / V-05: check_type plans dispatch and fail isolation tests."""

    def test_dispatch_reached_by_check_content(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Cites 62zek-fof27",
            )
            drifts = check_engine.check_content(repo, "plans", include_untracked=True)
            missing = [d for d in drifts if d.rule == "check.plan-spec-link-missing"]
            self.assertEqual(len(missing), 1)

    def test_single_dispatch_plans_and_all(self) -> None:
        """V-05: verify single dispatch (exactly 1 finding) on both check_type('plans') and check_types(['all'])."""
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            _create_spec(repo, "62zek-fof27")
            _create_plan(
                repo,
                "40qad-ked18",
                concern="Cites 62zek-fof27",
            )
            # check_type('plans') -> exactly 1
            drifts_plans = check_engine.check_type(
                repo, "plans", include_untracked=True
            )
            missing_plans = [
                d for d in drifts_plans if d.rule == "check.plan-spec-link-missing"
            ]
            self.assertEqual(len(missing_plans), 1)

            # check_types(['all']) -> exactly 1
            drifts_all = check_engine.check_types(repo, ["all"], include_untracked=True)
            missing_all = [
                d for d in drifts_all if d.rule == "check.plan-spec-link-missing"
            ]
            self.assertEqual(len(missing_all), 1)

    def test_fail_isolation_when_detector_raises(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            with mock.patch(
                "agent_workflows.check_engine.check_plan_spec_link_missing",
                side_effect=RuntimeError("simulated detector crash"),
            ):
                drifts = check_engine.check_content(repo, "plans")
                self.assertIsInstance(drifts, list)


class TestCliIpdSetFromSpec(unittest.TestCase):
    """E-02 / V-02: aw ipd set --from-spec CLI behavior tests."""

    def test_cli_set_from_spec_writes_bullet(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
            _create_spec(repo, "62zek-fof27")
            plan_path = _create_plan(repo, "temp01", status="to-review")

            proc = subprocess.run(
                [
                    "python3",
                    "-m",
                    "agent_workflows",
                    "ipd",
                    "set",
                    "--dir",
                    tmp,
                    "to-review",
                    "temp01",
                    "--from-spec",
                    "62zek-fof27",
                    "--yes",
                    "--no-commit",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            assert_field(plan_path, "from_spec", "62zek-fof27")

    def test_cli_refuse_unresolvable_id(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
            _create_spec(repo, "62zek-fof27")
            plan_path = _create_plan(repo, "temp01", status="to-review")

            proc = subprocess.run(
                [
                    "python3",
                    "-m",
                    "agent_workflows",
                    "ipd",
                    "set",
                    "--dir",
                    tmp,
                    "to-review",
                    "temp01",
                    "--from-spec",
                    "nosuch",
                    "--yes",
                    "--no-commit",
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("nosuch", proc.stdout + proc.stderr)
            assert_no_field(plan_path, "from_spec")

    def test_cli_clear_with_dash(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _create_minimal_repo(Path(tmp))
            subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
            _create_spec(repo, "62zek-fof27")
            plan_path = _create_plan(
                repo, "temp01", from_spec="62zek-fof27", status="to-review"
            )

            proc = subprocess.run(
                [
                    "python3",
                    "-m",
                    "agent_workflows",
                    "ipd",
                    "set",
                    "--dir",
                    tmp,
                    "to-review",
                    "temp01",
                    "--from-spec",
                    "-",
                    "--yes",
                    "--no-commit",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            assert_no_field(plan_path, "from_spec")


if __name__ == "__main__":
    unittest.main()

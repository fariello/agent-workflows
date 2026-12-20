"""Tests for spec id6 filenames (IPD 88div-fin86).

Covers the three deliverables:
  E-01 - the `aw specs new` producer (mints id6, clustered filename, `- Id:` metadata, lints clean);
  E-02 - the `normalize_plan_names.is_conformant(..., require_id6=...)` matrix;
  E-03 - the `aw check specs` grandfather cutover (pre-cutover grandfathered, post-cutover enforced);
  E-04 - the `aw rename specs <legacy> --to-id6` minting conversion (+ idempotence on an id6 spec);
  E-05 - the `--to-id6` reference rewrite + fail-loud on an un-auto-rewritable full-path citation.
"""

from __future__ import annotations

import io
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from agent_workflows import artifact_meta
from agent_workflows import check_engine as ce
from agent_workflows import cli

import pytest
from tests.record_builder import RecordBuilder


def _load_npn():
    return ce._load_normalizer()


@pytest.mark.core
class TestIsConformantRequireId6(unittest.TestCase):
    """E-02 / V-02: the additive require_id6 flag on the shared predicate."""

    def setUp(self):
        self.npn = _load_npn()
        self.assertIsNotNone(self.npn, "normalizer must be locatable")

    def test_legacy_spec_default_true_require_false(self):
        # A pure legacy timestamp name (slug not accidentally id6-shaped).
        legacy = "20260701-1200-01-old-task.spec.md"
        # Default preserves current behavior: legacy HHMM form conforms.
        self.assertTrue(self.npn.is_conformant(legacy, "spec"))
        # With require_id6 the legacy form is rejected (no id6 in the name).
        self.assertFalse(self.npn.is_conformant(legacy, "spec", require_id6=True))

    def test_clustered_spec_true_in_both_modes(self):
        clustered = "20260828-ap4jbr-01-ap4jbr-my-spec.spec.md"
        self.assertTrue(self.npn.is_conformant(clustered, "spec"))
        self.assertTrue(self.npn.is_conformant(clustered, "spec", require_id6=True))

    def test_other_types_default_behavior_unchanged(self):
        # A plan's legacy HHMM name still conforms by default (require_id6 not passed).
        plan_legacy = "20260701-1200-01-some-plan.ipd.md"
        self.assertTrue(self.npn.is_conformant(plan_legacy, "ipd"))
        # And the clustered plan name still conforms.
        plan_clustered = "20260701-setid-01-abc123-some-plan.ipd.md"
        self.assertTrue(self.npn.is_conformant(plan_clustered, "ipd"))


class _RepoTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="aw_test_specid6_"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        subprocess.run(["git", "init", "-q"], cwd=self.tmp, check=True)
        subprocess.run(
            ["git", "config", "user.email", "t@e.com"], cwd=self.tmp, check=True
        )
        subprocess.run(["git", "config", "user.name", "T"], cwd=self.tmp, check=True)
        self.specs = self.tmp / ".aw" / "records" / "specs"
        self.plans = self.tmp / ".aw" / "records" / "plans" / "pending"
        self.config_dir = self.tmp / ".aw" / "config"
        self.specs.mkdir(parents=True, exist_ok=True)
        self.plans.mkdir(parents=True, exist_ok=True)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        (self.config_dir / "project.json").write_text(
            '{"cutovers": {"spec_id6": "2026-08-28"}}',
            encoding="utf-8",
        )

    def _run(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = cli.main(argv + ["--dir", str(self.tmp)])
            except SystemExit as e:
                rc = int(e.code or 0)
        return rc, out.getvalue() + err.getvalue()

    def _commit(self):
        subprocess.run(["git", "add", "-A"], cwd=self.tmp, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "fixture"], cwd=self.tmp, check=True
        )


class TestSpecProducer(_RepoTestCase):
    """E-01 / V-01: aw specs new."""

    def test_new_preview_then_apply_conformant(self):
        rc, out = self._run(["specs", "new", "--title", "My Spec", "--slug", "my-spec"])
        self.assertEqual(rc, 0, out)
        self.assertIn("would write", out)
        # nothing written on preview
        self.assertEqual(list(self.specs.glob("**/*.spec.md")), [])

        rc, out = self._run(
            ["specs", "new", "--title", "My Spec", "--slug", "my-spec", "--apply"]
        )
        self.assertEqual(rc, 0, out)
        files = list(self.specs.glob("**/*.spec.md"))
        self.assertEqual(len(files), 1, out)
        f = files[0]
        text = f.read_text(encoding="utf-8")
        # id6 present in the YAML mirror and companion log
        id6 = artifact_meta.read_mirror_id6(text)
        self.assertIsNotNone(id6, text)
        assert id6 is not None
        st = artifact_meta.read(
            id6, project_context=artifact_meta.legacy_context(self.tmp)
        )
        self.assertEqual(st.id6, id6)
        self.assertEqual(st.type, "spec")
        self.assertEqual(st.set_id, "my-spec")
        self.assertNotEqual(st.set_id, id6)
        # filename shape: YYYYMMDD-<mnemonic>-01-<id6>-<slug>.spec.md
        self.assertRegex(f.name, rf"^\d{{8}}-my-spec-01-{id6}-my-spec\.spec\.md$")
        # name-check + content-check clean
        npn = _load_npn()
        self.assertTrue(npn.is_conformant(f.name, "spec", require_id6=True))
        rc, out = self._run(["specs", "check"])
        self.assertEqual(rc, 0, out)

    @pytest.mark.core
    def test_new_requires_title(self):
        rc, out = self._run(["specs", "new", "--slug", "x"])
        self.assertEqual(rc, 2, out)


@pytest.mark.core
class TestCheckGrandfatherCutover(_RepoTestCase):
    """E-03 / V-03: aw check specs grandfathers pre-cutover, enforces post-cutover."""

    def _materialize_spec(self, filename: str, id6: str, *, when: str = "2026-01-01"):
        return RecordBuilder(self.tmp).materialize(
            "spec",
            id6=id6,
            destination=f"specs/{filename}",
            fields={
                "status": "reviewed",
                "title": "X",
                "author": "aw specs",
                "set": id6,
                "order": 1,
            },
            body="# Spec: X\n\n## Scope\n\nSpec scope.\n",
            events=[{"op": "note", "message": f"{when} created (aw specs): x"}],
        )

    def test_pre_cutover_legacy_grandfathered(self):
        # A spec dated the day BEFORE the cutover keeps its legacy name conformant.
        self._materialize_spec("20260827-1200-01-pre-cutover.spec.md", "sp1001")
        rc, out = self._run(["check", "specs", "names"])
        self.assertEqual(rc, 0, out)

    def test_cutover_boundary(self):
        # Exactly at the cutover date with a legacy name -> flagged; day before -> not flagged.
        before = "20260827-1200-01-day-before.spec.md"  # cutover is 20260828
        at = "20260828-1200-01-at-cutover.spec.md"
        self.assertFalse(ce._spec_requires_id6(before))
        self.assertTrue(ce._spec_requires_id6(at))

    def test_post_cutover_legacy_flagged_with_recovery(self):
        self._materialize_spec("20260828-1200-01-post-cutover.spec.md", "sp1002")
        rc, out = self._run(["check", "specs", "names"])
        self.assertEqual(rc, 1, out)
        # The engine-level drift carries the id6-minting recovery command (the human/agent
        # renderer canonicalizes the surface message, so assert on the engine detail directly).
        drift = ce.check_names(self.tmp, "specs")
        self.assertEqual(len(drift), 1, drift)
        self.assertEqual(drift[0].rule, "check.name-nonconformant")
        self.assertIn("--to-id6", drift[0].detail)

    def test_post_cutover_clustered_ok(self):
        self._materialize_spec(
            "20260828-abc123-01-abc123-post.spec.md", "abc123", when="2026-08-28"
        )
        rc, out = self._run(["check", "specs", "names"])
        self.assertEqual(rc, 0, out)

    def test_dynamic_cutover_custom_date_honored(self):
        # When cutover is dynamically set to 2026-09-10 in project.json:
        (self.config_dir / "project.json").write_text(
            '{"cutovers": {"spec_id6": "2026-09-10"}}',
            encoding="utf-8",
        )
        self._materialize_spec("20260828-1200-01-post-legacy.spec.md", "sp1003")
        # 20260828 is now grandfathered under dynamic 2026-09-10 cutover
        drift = ce.check_names(self.tmp, "specs")
        self.assertEqual(len(drift), 0, drift)

        # But a spec dated 20260910 is flagged
        self._materialize_spec("20260910-1200-01-post-dynamic.spec.md", "sp1004")
        drift = ce.check_names(self.tmp, "specs")
        self.assertEqual(len(drift), 1, drift)
        self.assertIn("--to-id6", drift[0].detail)

    def test_fallback_to_constant_when_unconfigured(self):
        (self.config_dir / "project.json").unlink()
        # Pre-fallback date is grandfathered
        self._materialize_spec("20260827-1200-01-pre-cutover.spec.md", "sp1005")
        drift = ce.check_names(self.tmp, "specs")
        self.assertEqual(len(drift), 0, "pre-cutover grandfathered under fallback")
        # Cutover date itself is flagged under fallback
        self._materialize_spec("20260828-1200-01-at-cutover.spec.md", "sp1006")
        drift = ce.check_names(self.tmp, "specs")
        self.assertEqual(len(drift), 1, "cutover flagged under fallback")


class TestToId6Rename(_RepoTestCase):
    """E-04/E-05 / V-04/V-05: --to-id6 minting rename + refs + idempotence + fail-loud."""

    def _write_dated_legacy_spec(self, name="20260701-1200-01-legacy.spec.md"):
        (self.specs / name).write_text(
            "# Spec: Legacy\n\n"
            "- Date: 2026-07-01\n"
            "- Status: reviewed\n"
            "- Author: a\n\n"
            "## Workflow history\n"
            "- 2026-07-01 created (aw specs): legacy\n\n"
            "## Scope\n\nLegacy spec.\n",
            encoding="utf-8",
        )
        return self.specs / name

    def test_to_id6_preview_then_apply_injects_and_rewrites(self):
        (self.config_dir / "project.json").write_text(
            '{"cutovers": {"spec_id6": "2026-08-28"}, "metadata_schema": 2}\n',
            encoding="utf-8",
        )
        src = self._write_dated_legacy_spec()
        citer = Path(
            RecordBuilder(self.tmp).plan(
                id6="pl1234",
                when="2026-07-01",
                set="set",
                order=1,
                slug="cite",
                body=(
                    "## Goal\n\nsee 20260701-1200-01-legacy.spec.md and "
                    ".aw/records/specs/20260701-1200-01-legacy.spec.md\n"
                ),
            )
        )
        self._commit()

        rc, out = self._run(["rename", "specs", src.name, "--to-id6"])
        self.assertEqual(rc, 0, out)
        self.assertIn("would inject", out)
        self.assertIn("would rewrite", out)
        # still unrenamed on preview
        self.assertTrue(src.exists())

        rc, out = self._run(
            ["rename", "specs", src.name, "--to-id6", "--apply", "--no-commit"]
        )
        self.assertEqual(rc, 0, out)
        self.assertFalse(src.exists())
        new_files = list(self.specs.glob("*.spec.md"))
        self.assertEqual(len(new_files), 1, out)
        new = new_files[0]
        new_text = new.read_text(encoding="utf-8")
        id6 = artifact_meta.read_mirror_id6(new_text)
        self.assertIsNotNone(id6, new_text)
        assert id6 is not None
        st = artifact_meta.read(
            id6, project_context=artifact_meta.legacy_context(self.tmp)
        )
        self.assertEqual(st.id6, id6)
        self.assertEqual(st.type, "spec")
        self.assertEqual(st.set_id, "legacy")
        self.assertRegex(new.name, rf"^20260701-legacy-01-{id6}-legacy\.spec\.md$")
        # both the bare-filename citation and the full-path citation were rewritten
        cite_text = citer.read_text(encoding="utf-8")
        self.assertNotIn("20260701-1200-01-legacy.spec.md", cite_text)
        self.assertIn(new.name, cite_text)
        self.assertIn(f".aw/records/specs/{new.name}", cite_text)

    def test_to_id6_idempotent_on_clustered_spec(self):
        # A spec that already carries a YAML mirror id and a clustered name reuses its id6, no re-mint/rename.
        name = "20260701-o3bq8p-01-o3bq8p-legacy.spec.md"
        RecordBuilder(self.tmp).materialize(
            "spec",
            id6="o3bq8p",
            destination=f"specs/{name}",
            fields={
                "status": "reviewed",
                "title": "Legacy",
                "author": "aw specs",
                "set": "o3bq8p",
                "order": 1,
            },
            body="# Spec: Legacy\n\n## Scope\n\nLegacy.\n",
            events=[{"op": "note", "message": "2026-07-01 created (aw specs): legacy"}],
        )
        self._commit()
        rc, out = self._run(["rename", "specs", "o3bq8p", "--to-id6"])
        self.assertEqual(rc, 0, out)
        self.assertIn("no re-mint", out)
        # name unchanged (already clustered with its own id6 as setid)
        self.assertTrue((self.specs / name).exists())

    def test_to_id6_fail_loud_on_unrewritable_path_citation(self):
        src = self._write_dated_legacy_spec()
        # a scanned file (a plan) cites the spec by a DIFFERENT directory path.
        bad = self.plans / "20260701-set-01-pl1234-bad.ipd.md"
        bad.write_text(
            "# IPD\n\nwrong dir: some/other/dir/20260701-1200-01-legacy.spec.md\n",
            encoding="utf-8",
        )
        self._commit()
        # preview warns
        rc, out = self._run(["rename", "specs", src.name, "--to-id6"])
        self.assertEqual(rc, 0, out)
        self.assertIn("WARNING", out)
        self.assertIn("some/other/dir", out)
        # apply fails loud, does not rename
        rc, out = self._run(
            ["rename", "specs", src.name, "--to-id6", "--apply", "--no-commit"]
        )
        self.assertEqual(rc, 2, out)
        self.assertIn("cannot auto-rewrite", out)
        self.assertTrue(src.exists())


class TestToId6DatedLegacyNames(_RepoTestCase):
    """73vim-jey31 + 74kef-yox53: `--to-id6` on a DATED legacy name (no HHMM-NN segment), and the no-bullet case.

    73vim-jey31: these names used to come back unchanged with no error, so the verb reported a rename
    whose source and destination were the same string. 74kef-yox53: a file with no `- Status:`/`- Date:`
    bullet had its `- Id:` inserted under the H1, i.e. into the document body.
    """

    def setUp(self):
        super().setUp()
        self.wt = self.tmp / ".aw" / "records" / "walkthroughs"
        self.wt.mkdir(parents=True)

    def test_dated_walkthrough_with_bullets_gets_a_clustered_name_and_an_id_bullet(
        self,
    ):
        src = self.wt / "20260821-probe-rescope-walkthrough.walkthrough.md"
        src.write_text(
            "# Probe\n\n- Date: 2026-08-21\n- Author: a\n\n## Why\n\nx\n",
            encoding="utf-8",
        )
        self._commit()
        rc, out = self._run(
            ["rename", "walkthroughs", str(src), "--to-id6", "--apply", "--no-commit"]
        )
        self.assertEqual(rc, 0, out)
        (new,) = list(self.wt.glob("*.md"))
        text = new.read_text(encoding="utf-8")
        id6 = artifact_meta.read_mirror_id6(text)
        self.assertIsNotNone(id6, text)
        assert id6 is not None
        self.assertEqual(
            new.name,
            f"20260821-probe-rescope-01-{id6}-probe-rescope-walkthrough.walkthrough.md",
        )
        st = artifact_meta.read(
            id6, project_context=artifact_meta.legacy_context(self.tmp)
        )
        self.assertEqual(st.id6, id6)
        self.assertEqual(st.type, "walkthrough")
        self.assertEqual(st.set_id, "probe-rescope")

    def test_bulletless_file_is_renamed_but_gets_no_id_in_its_body(self):
        body = "# Decision log\n\nAuthor: a\nDate: 2026-08-23\n\n## Decisions\n\nx\n"
        src = self.wt / "20260823-probe-decisions.walkthrough.md"
        src.write_text(body, encoding="utf-8")
        self._commit()
        rc, out = self._run(["rename", "walkthroughs", str(src), "--to-id6"])
        self.assertEqual(rc, 0, out)
        self.assertIn("FILENAME ONLY", out)
        self.assertNotIn("would inject", out)
        rc, out = self._run(
            ["rename", "walkthroughs", str(src), "--to-id6", "--apply", "--no-commit"]
        )
        self.assertEqual(rc, 0, out)
        (new,) = list(self.wt.glob("*.md"))
        self.assertRegex(
            new.name,
            r"^20260823-probe-01-([0-9a-z]{6})-probe-decisions\.walkthrough\.md$",
        )
        self.assertEqual(new.read_text(encoding="utf-8"), body)

    def test_set_or_order_without_to_id6_is_refused_not_a_silent_success(self):
        src = RecordBuilder(self.tmp).materialize(
            "walkthrough",
            id6="wt2001",
            destination="walkthroughs/20260823-probe-decisions.walkthrough.md",
            fields={"set": "probe", "order": 1, "target_id": "abc123"},
            body="# Probe\n\nBody.\n",
        )
        self._commit()
        rc, out = self._run(
            ["rename", "walkthroughs", str(src), "--set", "demo", "--order", "1"]
        )
        self.assertEqual(rc, 2, out)
        self.assertIn("--to-id6", out)
        self.assertTrue(src.exists())

    @pytest.mark.core
    def test_slug_only_rename_of_a_dated_name_is_unchanged(self):
        from agent_workflows import artifact_rename as ar

        self.assertEqual(
            ar.compute_target_name(
                "20260823-probe-decisions.walkthrough.md",
                "walkthroughs",
                new_slug="other",
            ),
            ("20260823-other.walkthrough.md", None),
        )

    def test_a_spec_still_gets_its_bullet(self):
        p = self.specs / "20260701-1200-01-bullet.spec.md"
        p.write_text(
            "# Spec: Spec\n\n"
            "- Date: 2026-07-01\n"
            "- Status: draft\n\n"
            "## Scope\n\nSpec scope.\n",
            encoding="utf-8",
        )
        self._commit()
        rc, out = self._run(
            ["rename", "specs", str(p), "--to-id6", "--apply", "--no-commit"]
        )
        self.assertEqual(rc, 0, out)
        (new,) = list(self.specs.glob("*.spec.md"))
        text = new.read_text(encoding="utf-8")
        id6 = artifact_meta.read_mirror_id6(text)
        self.assertIsNotNone(id6, text)
        assert id6 is not None
        self.assertEqual(new.name, f"20260701-bullet-01-{id6}-bullet.spec.md")
        self.assertIn(f"id: {id6}\nstatus: draft\n", text)
        state = artifact_meta.read(
            id6, project_context=artifact_meta.legacy_context(self.tmp)
        )
        self.assertEqual(state.id6, id6)
        self.assertEqual(state.status, "draft")
        self.assertEqual(state.set_id, "bullet")


@pytest.mark.core
class TestPinnedPermalinksAreNeverRewritten(unittest.TestCase):
    """A permalink pinned to a commit names the file AS IT WAS at that commit, so a rename must neither
    rewrite it (that would point the old commit at a name it never had) nor refuse over it as a stale
    path. Covers the shared reference rewriter and the --to-id6 stale-path guard."""

    OLD = "20260101-1200-01-probe.spec.md"
    NEW = "20260101-abc123-01-abc123-probe.spec.md"
    LINK = (
        "https://github.com/o/r/blob/4763eb8de8784aff4547015efe68546c11ab0f92/"
        ".aw/records/specs/20260101-1200-01-probe.spec.md#L1"
    )

    def _repo(self, body):
        root = Path(tempfile.mkdtemp(prefix="aw_test_permalink_"))
        self.addCleanup(lambda: shutil.rmtree(root, ignore_errors=True))
        (root / ".aw" / "records" / "specs" / "approved").mkdir(parents=True)
        cite = (
            root
            / ".aw"
            / "records"
            / "research"
            / "20260101-r-01-rrr111-cite.findings.md"
        )
        cite.parent.mkdir(parents=True)
        cite.write_text(body, encoding="utf-8")
        return root, cite

    def test_rewriter_leaves_a_pinned_link_and_its_label_but_rewrites_plain_citations(
        self,
    ):
        from agent_workflows import artifact_refs as refs

        body = (
            f"pinned: [`20260101-1200-01` line 1]({self.LINK})\n"
            f"bare pinned: {self.LINK}\n"
            f"live: .aw/records/specs/approved/{self.OLD}\n"
        )
        root, cite = self._repo(body)
        refs.apply_reference_rewrites(
            refs.plan_reference_rewrites(root, {self.OLD: self.NEW})
        )
        out = cite.read_text(encoding="utf-8")
        self.assertEqual(out.count(self.LINK), 2, out)
        self.assertIn("[`20260101-1200-01` line 1]", out)
        self.assertIn(f"live: .aw/records/specs/approved/{self.NEW}", out)

    def test_a_pinned_link_is_not_reported_as_an_unrewritable_stale_path(self):
        from agent_workflows import artifact_rename as ar

        root, _cite = self._repo(f"see {self.LINK}\n")
        found = ar.find_unrewritable_path_citations(
            root, self.OLD, root / ".aw" / "records" / "specs" / "approved"
        )
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()

"""Tests for `aw adopt` (IPD 61soy-seh38 E-07 / V-07): the DANGEROUS cases, not the happy path.

The happy path is the least interesting thing about this verb. What matters is the eight ways an
adoption can quietly do permanent damage, each of which is measured here:

  1. a body carrying a BULLET `- Id: <id6>` must NOT have that id6 adopted (the forged-identity case
     `AGENTS.md` warns about: such a line in a raw drop is almost always a quoted example);
  2. a body opening with a YAML `---` fence carrying `id: <id6>` must likewise not have it adopted,
     which is the dialect the research destination ACTUALLY uses and therefore the shape this verb
     meets first;
  3. a `fail`-severity leak must refuse BEFORE any write (asserted on the filesystem: the
     destination does not exist and the original still does);
  4. the `--allow-leaks` override must proceed AND record the findings, while the leaked STRING is
     absent from the adopted artifact (recording a `Finding`'s evidence excerpt verbatim would copy
     the leak into a tracked file and make the record fail `aw sanitize` forever after);
  5. a body with em dashes and unusual formatting must survive BYTE-IDENTICAL;
  6. more than one input path must be refused (no bulk adoption, ever);
  7. a drop whose content already exists as a record must be FLAGGED in the preview (re-adopting
     mints a SECOND id6 for content that already has one, which `aw check` cannot detect because
     there is no id6 COLLISION);
  8. a failure injected at the index-refresh step must leave the original in the inbox and no
     partial artifact in the records tree.

Every case is built in a TEMPORARY repo. No test reads the real `.aw/inbox/`, which is gitignored,
machine-specific, and empties as drops are adopted, so a test pinned to it passes today and fails
tomorrow (there is an explicit assertion guarding that below).

The leak fixture is modeled on the REAL measured case rather than an invented one: a `home-path`
plus `handle` pair on a single line, which is exactly what a live drop carried when this was written.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import io
import json
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import pytest

from agent_workflows import artifact_adopt as adopt
from agent_workflows import artifact_core
from agent_workflows import artifact_meta
from agent_workflows import artifact_naming
from agent_workflows import cli
from agent_workflows import ipd_lifecycle
from agent_workflows import platform_lock
from agent_workflows import research_contract
from tests.record_builder import RecordBuilder


# The leak fixture, assembled FROM FRAGMENTS so this test file does not itself contain a plain copy
# of a leak token (the same discipline `leak_sanitizer` applies to its own source, which is why that
# module and this kind of test are on the sanitizer's `_ALLOWED_PATHS` list).
_LEAK_USER = "gfa" + "riello"
_LEAK_LINE = (
    "See /home/" + _LEAK_USER + "/VC/agent-workflows/notes.md for the raw data."
)


class _AdoptRepo(unittest.TestCase):
    """A throwaway repo with an inbox and a research tree."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="aw_test_adopt_"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.inbox = self.tmp / ".aw" / "inbox"
        self.research = self.tmp / ".aw" / "records" / "research"
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.research.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["git", "init", "-q", "."],
            cwd=str(self.tmp),
            check=True,
            capture_output=True,
        )

    # -- helpers -----------------------------------------------------------------------

    def _drop(self, name: str, text: str) -> Path:
        p = self.inbox / name
        # Bytes, not text mode: text mode would translate "\n" to CRLF on Windows.
        p.write_bytes(text.encode("utf-8"))
        return p

    def _run(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = cli.main(argv + ["--dir", str(self.tmp)])
            except SystemExit as e:  # pragma: no cover - argparse usage exits
                rc = int(e.code or 0)
        return rc, out.getvalue() + err.getvalue()

    def _adopted_files(self):
        # No INDEX.md is excluded: adoption regenerates no manifest (spec 45xew-rij49 4.5), so one
        # appearing in the research tree would be counted here and fail the caller's assertion.
        return sorted(self.research.rglob("*.md"))

    def _adopted_prompts(self):
        prompts_dir = self.tmp / ".aw" / "records" / "prompts"
        if not prompts_dir.is_dir():
            return []
        return sorted(
            p
            for p in prompts_dir.rglob("*.md")
            if p.name.lower() != "readme.md"
            and "local" not in p.relative_to(prompts_dir).parts
            and "untracked" not in p.relative_to(prompts_dir).parts
        )


class BodyDeclaredId6IsNeverAdoptedTests(_AdoptRepo):
    """Case 1 + 2: neither front-matter dialect's id6 is ever adopted."""

    def test_bullet_dialect_id6_is_reported_but_not_adopted(self):
        src = self._drop(
            "widget-audit-research-report.md",
            "# Widget audit\n\nBody.\n\n- Id: abc123\n",
        )
        rc, out = self._run(["adopt", str(src)])
        self.assertEqual(rc, 0, out)
        # Reported as present-but-not-adopted...
        self.assertIn("abc123", out)
        self.assertIn("NOT ADOPTED", out)
        # ...and the plan's minted id6 is a DIFFERENT token.
        plan, err = adopt.plan_adoption(repo_root=self.tmp, source=src)
        self.assertIsNone(err)
        assert plan is not None
        self.assertNotEqual(plan.id6, "abc123")
        self.assertIn("abc123", plan.body_identities.bullet_declared)

    def test_yaml_dialect_id6_is_reported_but_not_adopted(self):
        # The dialect the RESEARCH destination actually uses (spec 5.8), and the one an external
        # LLM report is most likely to open with. A guard written against `^- Id:` alone misses it.
        src = self._drop(
            "metastore-research-report.md",
            "---\nid: abc123\nset: metastore\nstatus: reference\n---\n\n# Metastore\n\nBody.\n",
        )
        plan, err = adopt.plan_adoption(repo_root=self.tmp, source=src)
        self.assertIsNone(err)
        assert plan is not None
        self.assertIn("abc123", plan.body_identities.yaml_declared)
        self.assertNotEqual(plan.id6, "abc123")
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 0, out)
        files = self._adopted_files()
        self.assertEqual(len(files), 1, files)
        self.assertNotIn("abc123", files[0].name)

    def test_a_quoted_bullet_id_that_collides_with_a_live_owner_is_refused(self):
        """The VERBATIM body can itself forge a declaration; the collision case must refuse.

        FOUND BY MEASUREMENT, not by reading the plan. `check_engine._ID_LINE_RE` is applied to the
        WHOLE FILE, so a bullet `- Id: <id6>` line anywhere in an adopted artifact (including one
        merely QUOTED inside an external report) is harvested by `aw check` as that artifact's
        DECLARED identity. When a real artifact already owns that id6, `check.id6-collision` fires,
        which is exactly the forged-identity condition this verb exists to prevent, arriving through
        the preserved body rather than through the mint.
        """
        plans = self.tmp / ".aw" / "records" / "plans" / "pending"
        plans.mkdir(parents=True, exist_ok=True)
        (plans / "20260901-someset-01-abc123-a-real-plan.ipd.md").write_text(
            RecordBuilder().plan(id6="abc123", text_only=True), encoding="utf-8"
        )
        src = self._drop(
            "quoting-research-report.md",
            "# Report\n\nThe grammar looks like this:\n\n- Id: abc123\n\nend.\n",
        )
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 2, out)
        self.assertIn("already the identity of a real artifact", out.lower())
        self.assertEqual(self._adopted_files(), [])
        self.assertTrue(src.is_file())

    def test_a_quoted_bullet_id_owning_nothing_is_reported_and_allowed(self):
        """The refusal is PROPORTIONATE: a quoted id6 that owns nothing must not block adoption.

        Refusing every document that happens to quote the grammar would make the verb unusable on
        exactly the research reports it exists to adopt, so the guard fires only on a real collision.
        """
        src = self._drop(
            "harmless-research-report.md",
            "# Report\n\nExample only:\n\n- Id: abc123\n",
        )
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(self._adopted_files()), 1)

    def test_no_collision_drift_after_adopting_a_body_that_quotes_an_id(self):
        from agent_workflows import check_engine as check

        src = self._drop(
            "quoteclean-research-report.md", "# Report\n\nExample:\n\n- Id: abc123\n"
        )
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 0, out)
        drift = check.check_collisions(self.tmp, include_retired=True)
        self.assertEqual([d.rule for d in drift], [], [d._asdict() for d in drift])

    def test_a_horizontal_rule_is_not_mistaken_for_front_matter(self):
        # Narrowness matters in the other direction too: only a LEADING fence is front matter.
        src = self._drop(
            "rule-research-report.md", "# Title\n\ntext\n\n---\nid: abc123\n---\n"
        )
        plan, err = adopt.plan_adoption(repo_root=self.tmp, source=src)
        self.assertIsNone(err)
        assert plan is not None
        self.assertEqual(plan.body_identities.yaml_declared, ())


class RepositoryWideCollisionSetTests(_AdoptRepo):
    """The collision set is repository-wide AND dialect-complete, not tree-scoped."""

    def test_set_includes_bullet_declared_ids_from_another_tree(self):
        plans = self.tmp / ".aw" / "records" / "plans" / "pending"
        plans.mkdir(parents=True, exist_ok=True)
        (plans / "20260908-someset-01-zzz111-a-plan.ipd.md").write_text(
            RecordBuilder().plan(id6="zzz111", text_only=True), encoding="utf-8"
        )
        ids = adopt.repository_id6s(self.tmp)
        self.assertIn(
            "zzz111", ids, "a plans-tree bullet id6 must be in the collision set"
        )

    def test_set_includes_yaml_declared_research_ids(self):
        (
            self.research / "20260908-topic-01-yyy222-a-report.research-report.md"
        ).write_text(
            RecordBuilder().research(
                id6="yyy222",
                when="2026-09-08",
                set="topic",
                order=1,
                topic=[],
                model="",
                research_kind="research-report",
                status="todo",
                outcome="none-yet",
                summary="x",
                consumed_by=[],
                body="\n# X\n",
                text_only=True,
            ),
            encoding="utf-8",
        )
        ids = adopt.repository_id6s(self.tmp)
        self.assertIn(
            "yyy222",
            ids,
            "a research YAML `id:` must be in the collision set; the bullet-only reader misses it",
        )


class LeakGateTests(_AdoptRepo):
    """Case 3 + 4: the gate refuses before writing, and the override records rules not text."""

    def _leaky_drop(self) -> Path:
        return self._drop(
            "leaky-research-report.md",
            "# Leaky report\n\n" + _LEAK_LINE + "\n\nMore body.\n",
        )

    def test_fail_severity_leak_refuses_before_any_write(self):
        src = self._leaky_drop()
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 2, out)
        self.assertIn("leak sanitizer", out)
        # The filesystem assertions are the point: nothing written, original intact.
        self.assertEqual(self._adopted_files(), [])
        self.assertTrue(src.is_file(), "the original must still be in the inbox")

    def test_the_gate_calls_scan_text_not_scan_working_tree(self):
        # `scan_working_tree` enumerates TRACKED files via `git ls-files`; an inbox drop is
        # gitignored, so a gate built on it would silently pass EVERYTHING.
        src = self._leaky_drop()
        report = adopt.scan_drop_for_leaks(
            self.tmp, src.read_text(encoding="utf-8"), src.name
        )
        self.assertEqual(report.scan_function, "leak_sanitizer.scan_text")
        self.assertTrue(report.has_fail)
        self.assertIn("home-path", report.fail_rules)
        self.assertIn("handle", report.fail_rules)

    def test_warn_only_drop_proceeds(self):
        src = self._drop("clean-research-report.md", "# Clean\n\nOrdinary body.\n")
        report = adopt.scan_drop_for_leaks(
            self.tmp, src.read_text(encoding="utf-8"), src.name
        )
        self.assertFalse(report.has_fail)
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(self._adopted_files()), 1)

    def test_override_proceeds_and_records_rules_but_never_the_leaked_string(self):
        src = self._leaky_drop()
        original = src.read_text(encoding="utf-8")
        rc, out = self._run(
            [
                "adopt",
                str(src),
                "--allow-leaks",
                "--yes",
                "--actor",
                "test-actor",
                "--apply",
            ]
        )
        self.assertEqual(rc, 0, out)
        files = self._adopted_files()
        self.assertEqual(len(files), 1, files)
        adopted = files[0].read_text(encoding="utf-8")
        # The RULE NAMES and the actor are recorded (the override is auditable)...
        self.assertIn("home-path", adopted)
        self.assertIn("handle", adopted)
        self.assertIn("test-actor", adopted)
        self.assertIn("leak-gate override", adopted)
        # ...and the leaked string appears ONLY in the verbatim body, which is exactly the one place
        # it cannot be removed without corrupting the document. The AUDIT NOTE must not repeat it,
        # or the note itself would be a second copy of the leak.
        note_end = adopted.index(original)
        header = adopted[:note_end]
        self.assertNotIn(_LEAK_USER, header)
        self.assertNotIn("/home/", header)

    def test_allow_leaks_refuses_without_a_tty_and_without_an_attestation(self):
        # The established fence: no TTY on BOTH streams means the automatic decision applies, and
        # the automatic decision must be the SAFE one (refuse), never a hang and never acceptance.
        src = self._leaky_drop()
        rc, out = self._run(["adopt", str(src), "--allow-leaks", "--apply"])
        self.assertEqual(rc, 2, out)
        self.assertIn("needs a human", out)
        self.assertEqual(self._adopted_files(), [])
        self.assertTrue(src.is_file())

    def test_interactivity_predicate_requires_both_streams_and_honors_ci(self):
        class _TTY:
            def isatty(self):
                return True

        class _Pipe:
            def isatty(self):
                return False

        self.assertTrue(
            adopt.leak_gate_is_interactive(stdin=_TTY(), stdout=_TTY(), environ={})
        )
        self.assertFalse(
            adopt.leak_gate_is_interactive(stdin=_TTY(), stdout=_Pipe(), environ={})
        )
        self.assertFalse(
            adopt.leak_gate_is_interactive(
                stdin=_TTY(), stdout=_TTY(), environ={"CI": "true"}
            )
        )


class VerbatimBodyTests(_AdoptRepo):
    """Case 5: the body survives byte-identical, em dashes and all."""

    BODY = (
        "# A Report \u2014 With Em Dashes\n"
        "\n"
        "Text with an em dash \u2014 and an en dash \u2013 and trailing spaces.   \n"
        "\ttab-indented line\n"
        "\n"
        "  * odd bullet spacing\n"
        "\n"
        "Final line with no newline at end"
    )

    def test_body_is_byte_identical_after_adoption(self):
        src = self._drop("dashes-research-report.md", self.BODY)
        before = src.read_bytes()
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 0, out)
        files = self._adopted_files()
        self.assertEqual(len(files), 1, files)
        # Decode the raw bytes (no newline translation) so a CRLF-writing product cannot pass.
        adopted = files[0].read_bytes().decode("utf-8")
        self.assertTrue(
            adopted.endswith(self.BODY),
            "the body must be appended VERBATIM below the front matter and provenance",
        )
        self.assertEqual(before.decode("utf-8"), self.BODY)


class BulkRefusalTests(_AdoptRepo):
    """Case 6: more than one path is refused with a stated reason."""

    def test_two_paths_are_refused_and_nothing_is_written(self):
        a = self._drop("a-research-report.md", "# A\n")
        b = self._drop("b-research-report.md", "# B\n")
        rc, out = self._run(["adopt", str(a), str(b), "--apply"])
        self.assertEqual(rc, 2, out)
        self.assertIn("exactly ONE", out)
        self.assertEqual(self._adopted_files(), [])
        self.assertTrue(a.is_file())
        self.assertTrue(b.is_file())

    def test_zero_paths_is_a_usage_error(self):
        rc, out = self._run(["adopt"])
        self.assertEqual(rc, 2, out)


class AlreadyAdoptedWarningTests(_AdoptRepo):
    """Case 7: a drop whose content is already a record is FLAGGED (not refused)."""

    BODY = "# Metastore research\n\nThe body of a report that was already filed.\n"

    def _seed_adopted_copy(self) -> Path:
        shard = self.research / "reference" / "202609"
        shard.mkdir(parents=True, exist_ok=True)
        p = (
            shard
            / "20260901-metastore-01-85koy-sir87-metastore.gemini31prohigh.research-report.md"
        )
        p.write_text(
            RecordBuilder().research(
                id6="85koy-sir87",
                when="2026-09-01",
                set="metastore",
                order=1,
                topic=[],
                model="gemini31prohigh",
                research_kind="research-report",
                status="reference",
                outcome="informational",
                summary="seeded",
                consumed_by=[],
                body="\n" + self.BODY,
                text_only=True,
            ),
            encoding="utf-8",
        )
        return p

    def test_identical_body_is_flagged_in_the_preview_as_already_adopted(self):
        self._seed_adopted_copy()
        src = self._drop("metastore-research-report.gemini31prohigh.agy.md", self.BODY)
        rc, out = self._run(["adopt", str(src)])
        self.assertEqual(rc, 0, out)
        self.assertIn("may already be adopted", out)
        self.assertIn("85koy-sir87", out)
        # A WARNING, not a refusal: the human decides, exactly as with the leak gate.
        self.assertTrue(src.is_file())

    def test_the_warning_does_not_block_apply(self):
        self._seed_adopted_copy()
        src = self._drop("metastore-research-report.gemini31prohigh.agy.md", self.BODY)
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 0, out)
        self.assertFalse(src.exists())

    def test_a_distinct_drop_is_not_flagged(self):
        self._seed_adopted_copy()
        src = self._drop(
            "unrelated-research-report.md",
            "# Something else entirely\n\nDifferent text.\n",
        )
        rc, out = self._run(["adopt", str(src)])
        self.assertEqual(rc, 0, out)
        self.assertNotIn("may already be adopted", out)


class FailureOrderingTests(_AdoptRepo):
    """Case 8: the destructive step is LAST, so no failure point loses the file."""

    def test_index_refresh_failure_rolls_back_and_leaves_the_original(self):
        src = self._drop("ordered-research-report.md", "# Ordered\n\nBody.\n")
        plan, err = adopt.plan_adoption(repo_root=self.tmp, source=src)
        self.assertIsNone(err)
        assert plan is not None

        def _boom(_repo_root):
            raise RuntimeError("injected index failure")

        result, apply_err = adopt.apply_adoption(
            plan, repo_root=self.tmp, refresh_index=_boom
        )
        self.assertIsNone(result)
        self.assertIsNotNone(apply_err)
        assert apply_err is not None
        self.assertIn("index refresh failed", apply_err)
        # Both halves of the invariant, asserted on the FILESYSTEM.
        self.assertTrue(src.is_file(), "the original must still be in the inbox")
        self.assertFalse(
            plan.destination.exists(),
            "no partial artifact may remain in the records tree",
        )

    def test_destination_write_failure_leaves_the_original(self):
        src = self._drop("blocked-research-report.md", "# Blocked\n\nBody.\n")
        plan, err = adopt.plan_adoption(repo_root=self.tmp, source=src)
        self.assertIsNone(err)
        assert plan is not None
        # Make the destination's parent a FILE so the atomic write cannot create it.
        blocker = plan.destination.parent
        shutil.rmtree(blocker, ignore_errors=True)
        blocker.write_text("not a directory", encoding="utf-8")
        result, apply_err = adopt.apply_adoption(plan, repo_root=self.tmp)
        self.assertIsNone(result)
        assert apply_err is not None
        self.assertIn("destination write failed", apply_err)
        self.assertTrue(src.is_file())

    def test_successful_adoption_removes_the_original_and_writes_the_artifact(self):
        src = self._drop("happy-research-report.md", "# Happy\n\nBody.\n")
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 0, out)
        self.assertFalse(
            src.exists(), "the original must be gone after a successful adoption"
        )
        files = self._adopted_files()
        self.assertEqual(len(files), 1, files)
        # No manifest is regenerated: no INDEX file anywhere, no refresh line, and the machine
        # payload reports that no refresh ran.
        self.assertEqual(
            sorted(p for p in self.tmp.rglob("INDEX.*") if p.name.startswith("INDEX.")),
            [],
        )
        self.assertNotIn("index refreshed", out)

    def test_successful_adoption_reports_no_index_refresh_in_json(self):
        src = self._drop("quiet-research-report.md", "# Quiet\n\nBody.\n")
        rc, out = self._run(["adopt", str(src), "--apply", "--json"])
        self.assertEqual(rc, 0, out)
        doc = json.loads(out)
        self.assertIs(doc["data"]["index_refreshed"], False)
        self.assertEqual(doc["data"]["index_detail"], "")
        self.assertEqual(
            sorted(p for p in self.tmp.rglob("INDEX.*") if p.name.startswith("INDEX.")),
            [],
        )
        self.assertFalse(src.exists())

    def test_existing_destination_is_not_clobbered(self):
        src = self._drop("clash-research-report.md", "# Clash\n\nBody.\n")
        plan, err = adopt.plan_adoption(repo_root=self.tmp, source=src)
        self.assertIsNone(err)
        assert plan is not None
        plan.destination.parent.mkdir(parents=True, exist_ok=True)
        plan.destination.write_text("pre-existing", encoding="utf-8")
        result, apply_err = adopt.apply_adoption(plan, repo_root=self.tmp)
        self.assertIsNone(result)
        assert apply_err is not None
        self.assertIn("refusing to overwrite", apply_err)
        self.assertEqual(plan.destination.read_text(encoding="utf-8"), "pre-existing")
        self.assertTrue(src.is_file())


class ScopeAndPreviewTests(_AdoptRepo):
    """The preview IS the confirmation surface; the inbox restriction is enforced."""

    def test_bare_invocation_writes_nothing_and_shows_the_proposal(self):
        src = self._drop("proposal-research-report.md", "# Proposal\n\nBody.\n")
        rc, out = self._run(["adopt", str(src)])
        self.assertEqual(rc, 0, out)
        for token in ("type:", "kind:", "slug:", "set:", "id6:", "destination:"):
            self.assertIn(token, out)
        self.assertIn("(suggested)", out)
        self.assertIn("re-run with --apply", out)
        self.assertEqual(self._adopted_files(), [])
        self.assertTrue(src.is_file())

    def test_a_path_outside_the_inbox_is_refused(self):
        outside = self.tmp / "stray-report.md"
        outside.write_text("# Stray\n", encoding="utf-8")
        rc, out = self._run(["adopt", str(outside), "--apply"])
        self.assertEqual(rc, 2, out)
        self.assertIn("outside", out)
        self.assertTrue(outside.is_file())

    def test_an_unsupported_destination_type_is_refused_with_the_reason(self):
        src = self._drop("typed-research-report.md", "# Typed\n\nBody.\n")
        rc, out = self._run(["adopt", str(src), "--type", "specs", "--apply"])
        self.assertEqual(rc, 2, out)
        self.assertIn("unsupported destination type", out)
        self.assertIn("research, prompts", out)
        self.assertEqual(self._adopted_files(), [])
        self.assertEqual(self._adopted_prompts(), [])

    def test_agent_mode_emits_the_structured_envelope(self):
        src = self._drop("agentmode-research-report.md", "# Agent mode\n\nBody.\n")
        rc, out = self._run(["adopt", str(src), "--agent"])
        self.assertEqual(rc, 0, out)
        payload = json.loads([ln for ln in out.splitlines() if ln.strip()][0])
        self.assertEqual(payload["schema"], "aw.agent/v1")
        self.assertEqual(payload["cmd"], "adopt")
        self.assertEqual(payload["outcome"], "preview")
        self.assertFalse(payload["applied"])
        kinds = sorted(c["kind"] for c in payload["changes"])
        self.assertEqual(kinds, ["create", "delete"], payload["changes"])

    def test_the_same_set_groups_successive_adoptions(self):
        # OQ-03's recommendation, made falsifiable: multi-file comparison sets COMPOSE from the
        # single-file verb because `plan_new` assigns the next NN within a set automatically.
        a = self._drop("topic-a-research-report.md", "# A\n\nBody A.\n")
        b = self._drop("topic-b-research-report.md", "# B\n\nBody B.\n")
        rc, out = self._run(["adopt", str(a), "--set", "shared", "--apply"])
        self.assertEqual(rc, 0, out)
        rc, out = self._run(["adopt", str(b), "--set", "shared", "--apply"])
        self.assertEqual(rc, 0, out)
        names = sorted(p.name for p in self._adopted_files())
        self.assertEqual(len(names), 2, names)
        orders = sorted(n.split("-")[2] for n in names)
        self.assertEqual(orders, ["01", "02"], names)


class SuggestionTests(_AdoptRepo):
    """Metadata suggestion reads the filename; every guess is shown for confirmation."""

    def test_model_facet_and_kind_are_suggested_from_the_filename(self):
        src = self._drop(
            "agent-skill-runtimes-research.gemini31prohigh.agy.md",
            "# Skills\n\nBody.\n",
        )
        plan, err = adopt.plan_adoption(repo_root=self.tmp, source=src)
        self.assertIsNone(err)
        assert plan is not None
        self.assertEqual(plan.suggestion.model, "gemini31prohigh")
        self.assertEqual(plan.suggestion.kind, "research-report")
        self.assertIn("model", plan.suggestion.suggested_fields)
        self.assertIn("kind", plan.suggestion.suggested_fields)

    def test_an_explicit_flag_is_not_marked_suggested(self):
        src = self._drop("explicit-research-report.md", "# Explicit\n\nBody.\n")
        plan, err = adopt.plan_adoption(
            repo_root=self.tmp, source=src, kind="findings", slug="my-slug"
        )
        self.assertIsNone(err)
        assert plan is not None
        self.assertEqual(plan.suggestion.kind, "findings")
        self.assertEqual(plan.suggestion.slug, "my-slug")
        self.assertNotIn("kind", plan.suggestion.suggested_fields)
        self.assertNotIn("slug", plan.suggestion.suggested_fields)

    def test_an_implementation_prompt_is_suggested_as_a_prompt_kind(self):
        src = self._drop(
            "run-analytics-spa-implementation-prompt.md", "# Prompt\n\nBody.\n"
        )
        plan, err = adopt.plan_adoption(repo_root=self.tmp, source=src)
        self.assertIsNone(err)
        assert plan is not None
        self.assertEqual(plan.suggestion.type, "prompts")
        self.assertEqual(plan.suggestion.kind, "run-once")
        self.assertFalse(plan.suggestion.type_ambiguous)

    def test_explicit_research_type_on_implementation_prompt_suggests_research_prompt(
        self,
    ):
        src = self._drop(
            "run-analytics-spa-implementation-prompt.md", "# Prompt\n\nBody.\n"
        )
        plan, err = adopt.plan_adoption(
            repo_root=self.tmp, source=src, type_="research"
        )
        self.assertIsNone(err)
        assert plan is not None
        self.assertEqual(plan.suggestion.type, "research")
        self.assertEqual(plan.suggestion.kind, "research-prompt")
        self.assertNotIn("type", plan.suggestion.suggested_fields)
        self.assertFalse(plan.suggestion.type_ambiguous)


class ConformanceOfTheAdoptedArtifactTests(_AdoptRepo):
    """The adopted artifact satisfies the repository-wide invariants that are the real criteria."""

    def test_adopted_artifact_passes_name_and_frontmatter_validation(self):
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import research_contract as R

        src = self._drop("conformance-research-report.md", "# Conformance\n\nBody.\n")
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 0, out)
        files = self._adopted_files()
        self.assertEqual(len(files), 1, files)
        parsed, name_err = R.parse_name(files[0].name)
        self.assertIsNone(name_err, name_err)
        assert parsed is not None
        data = _meta.front_matter_mapping(files[0].read_text(encoding="utf-8"))
        self.assertIsNotNone(data)
        assert data is not None
        self.assertEqual(data["id"], parsed.id6)
        self.assertEqual(data["status"], "todo")
        st = _meta.read(parsed.id6, project_context=_meta.legacy_context(self.tmp))
        self.assertEqual(st.id6, parsed.id6)
        self.assertEqual(st.type, "research")
        self.assertEqual(st.fields.get("status"), "todo")
        self.assertEqual(st.fields.get("research_kind"), "research-report")
        self.assertEqual(st.fields.get("set"), parsed.set_id)
        self.assertEqual(st.fields.get("order"), 1)
        self.assertEqual(st.fields.get("outcome"), "none-yet")
        self.assertTrue(st.fields.get("created"))
        self.assertTrue(st.fields.get("summary"))

    def test_id6_uniqueness_holds_under_the_existing_collision_check(self):
        from agent_workflows import check_engine as check

        src = self._drop("unique-research-report.md", "# Unique\n\nBody.\n")
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 0, out)
        drift = check.check_collisions(self.tmp, include_retired=True)
        offenders = [
            d
            for d in drift
            if d.rule in ("check.id6-collision", "check.id6-identity-slot")
        ]
        self.assertEqual(offenders, [], [d._asdict() for d in offenders])

    def test_aw_check_proves_nothing_about_a_research_id6_so_the_mint_must(self):
        """A clean `aw check` is a WEAKER guarantee here than it looks; pin the real one.

        MEASURED, and it corrects the plan's assumption in both halves. For a RESEARCH artifact:
          * `check_engine`'s declared-id map reads only the bullet `- Id:` dialect, so a research
            YAML `id:` contributes NOTHING to it; and
          * the filename identity-slot rule EXEMPTS the name, because `research-report` is not a
            member of the CLOSED `ARTIFACT_TYPE_FACETS` enum, so `parse_clustered` rejects it and
            `_identity_slot_token` returns None.
        So NEITHER collision rule fires, and two research files can carry the SAME id6 with
        `aw check` reporting clean. That gap is PRE-EXISTING and outside this plan's fence.

        The consequence for `aw adopt` is what this test pins: the uniqueness of an adopted research
        id6 rests ENTIRELY on the mint being made against the repository-wide, dialect-complete
        collision set, and on nothing downstream. If that injection regressed, no check would catch
        it, so it is asserted directly here.
        """
        from agent_workflows import check_engine as check
        from agent_workflows import artifact_naming as naming

        taken = "20260901-topic-01-tkntkn-taken.research-report.md"
        (self.research / taken).write_text(
            RecordBuilder().research(
                id6="tkntkn",
                when="2026-09-01",
                set="topic",
                order=1,
                topic=[],
                model="",
                research_kind="research-report",
                status="todo",
                outcome="none-yet",
                summary="x",
                consumed_by=[],
                body="\n# Taken\n",
                text_only=True,
            ),
            encoding="utf-8",
        )
        # Neither collision rule can see that id6 (the weakness this test documents).
        self.assertIsNone(naming.parse_clustered(taken))
        self.assertIsNone(check._identity_slot_token(taken))
        self.assertEqual(check.check_collisions(self.tmp, include_retired=True), [])
        # But the MINT sees it, because the collision set reads the YAML dialect.
        self.assertIn("tkntkn", adopt.repository_id6s(self.tmp))
        src = self._drop("mint-research-report.md", "# Mint\n\nBody.\n")
        plan, err = adopt.plan_adoption(repo_root=self.tmp, source=src)
        self.assertIsNone(err)
        assert plan is not None
        self.assertNotEqual(plan.id6, "tkntkn")

    def test_the_provenance_marker_is_present_and_names_the_original(self):
        src = self._drop("provenance-research-report.md", "# Provenance\n\nBody.\n")
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 0, out)
        adopted = self._adopted_files()[0].read_text(encoding="utf-8")
        self.assertIn("<!-- aw-adopt: provenance -->", adopted)
        self.assertIn("provenance-research-report.md", adopted)


class ModuleContractTests(unittest.TestCase):
    """Small invariants that are cheap to assert and expensive to lose."""

    def test_supported_types_include_research_and_prompts(self):
        self.assertEqual(adopt.SUPPORTED_TYPES, ("research", "prompts"))

    def test_the_leak_note_never_contains_matched_text(self):
        report = adopt.LeakReport(
            fail_rules=("home-path",),
            warn_rules=(),
            fail_locations=("drop.md:3",),
            warn_locations=(),
            scan_function="leak_sanitizer.scan_text",
        )
        note = adopt.render_leak_note(report, override_actor="someone")
        self.assertIn("home-path", note)
        self.assertIn("drop.md:3", note)
        self.assertIn("someone", note)
        self.assertNotIn("/home/", note)

    def test_a_rule_name_that_embeds_the_matched_token_is_redacted(self):
        # FOUND BY THIS TEST SUITE, NOT BY READING (see the module note on F-18's second half):
        # `build_ruleset` registers the auto-derived advisory patterns as `derived:<token>` and a
        # config-promoted hostname as `hostname:<token>`, so recording the RULE NAME verbatim writes
        # the leaked username or hostname into the tracked artifact just as surely as recording the
        # matched line would. The rule-name allowlist collapses those two namespaces to their class.
        secret = "somebody" + "-secret"
        self.assertEqual(
            adopt.safe_rule_name("derived:" + secret), "derived:<redacted>"
        )
        self.assertEqual(
            adopt.safe_rule_name("hostname:" + secret), "hostname:<redacted>"
        )
        # A structural or indexed config rule name carries no secret and passes through unchanged.
        for rule in (
            "home-path",
            "handle",
            "session-id",
            "repo-pattern-0",
            "user-hint-1",
        ):
            self.assertEqual(adopt.safe_rule_name(rule), rule)
        note = adopt.render_leak_note(
            adopt.LeakReport(
                fail_rules=("hostname:" + secret,),
                warn_rules=("derived:" + secret,),
                fail_locations=("drop.md:1",),
                warn_locations=("drop.md:1",),
                scan_function="leak_sanitizer.scan_text",
            ),
            override_actor="someone",
        )
        self.assertNotIn(secret, note)
        self.assertIn("<redacted>", note)


class PromptsAdoptionTests(_AdoptRepo):
    """Prompts destination adoption, prompt purity, metadata-log provenance, and rollback."""

    VERBATIM_PROMPT = (
        "# Audit Cache Tier \u2014 Prompt\n"
        "\n"
        "You are a systems architect auditing our cache layer.\n"
        "Keep em dashes \u2014 en dashes \u2013 and trailing spaces.   \n"
        "\tindented-line\n"
        "\n"
        "## Deliverable\n"
        "\n"
        "Return a downloadable markdown report with no final newline"
    )

    def test_prompt_dot_md_previews_prompts_destination_without_writing(self):
        src = self._drop("audit-cache.prompt.md", self.VERBATIM_PROMPT)
        rc, out = self._run(["adopt", str(src)])
        self.assertEqual(rc, 0, out)
        self.assertIn("type: prompts (suggested)", out)
        self.assertIn("status: pending", out)
        self.assertIn("author: (none)", out)
        self.assertIn("targets: (none)", out)
        self.assertIn("concerns: (none)", out)
        self.assertNotIn("model:", out)
        self.assertIn(".aw/records/prompts/pending/", out)
        self.assertIn(".prompt.md", out)
        self.assertIn(".aw/records/meta/", out)
        self.assertIn("zero blockquote", out)
        self.assertEqual(self._adopted_prompts(), [])
        self.assertTrue(src.is_file())

        rc_json, out_json = self._run(["adopt", str(src), "--json"])
        self.assertEqual(rc_json, 0, out_json)
        doc = json.loads(out_json)
        self.assertEqual(doc["data"]["type"], "prompts")
        self.assertEqual(doc["data"]["status"], "pending")
        self.assertIs(doc["data"]["type_ambiguous"], False)
        self.assertEqual(doc["data"]["type_alternatives"], [])

    def test_prompt_apply_preserves_purity_verbatim_bytes_and_passes_check_prompts(
        self,
    ):
        from agent_workflows import artifact_meta as _meta

        src = self._drop("audit-cache.prompt.md", self.VERBATIM_PROMPT)
        original_bytes = src.read_bytes()
        rc, out = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc, 0, out)
        self.assertFalse(src.exists(), "inbox copy must be removed after apply")
        prompts = self._adopted_prompts()
        self.assertEqual(len(prompts), 1, prompts)
        dest = prompts[0]
        self.assertTrue(dest.name.endswith(".prompt.md"), dest.name)
        self.assertEqual(dest.parent.name, "pending")

        raw_bytes = dest.read_bytes()
        first_nl = raw_bytes.index(b"\n")
        line1 = raw_bytes[:first_nl].decode("utf-8")
        rest = raw_bytes[first_nl + 1 :]
        self.assertTrue(line1.startswith("<!-- aw-managed-prompt: "), line1)
        self.assertTrue(line1.endswith("-->"), line1)
        self.assertEqual(
            rest,
            original_bytes,
            "every byte after line 1 must match the dropped prompt identically",
        )
        self.assertNotIn(b"<!-- aw-adopt:", raw_bytes)

        parsed = _meta.parse_staged_prompt_mirror(line1)
        id6 = parsed["id"]
        log_path = self.tmp / ".aw" / "records" / "meta" / f"{id6}.jsonl"
        self.assertTrue(log_path.is_file())
        ev0 = _meta.history(id6, project_context=_meta.legacy_context(self.tmp))[0]
        self.assertIn("audit-cache.prompt.md", ev0.get("message", ""))
        self.assertIn("leak_sanitizer.scan_text", ev0.get("message", ""))
        self.assertIn("fail=0", ev0.get("message", ""))

        rc_chk, out_chk = self._run(["check", "prompts"])
        self.assertEqual(rc_chk, 0, out_chk)

    def test_prompt_metadata_flags_populate_log_and_incompatible_flags_exit_2(self):
        from agent_workflows import artifact_meta as _meta

        src = self._drop("release-prep.prompt.md", "# Release prep\n\nRun checks.\n")
        rc, out = self._run(
            [
                "adopt",
                str(src),
                "--type",
                "prompts",
                "--kind",
                "session-handoff",
                "--set",
                "relprep",
                "--slug",
                "custom-prep",
                "--concerns",
                "release readiness",
                "--targets",
                "gpt56high",
                "--author",
                "maintainer",
                "--status",
                "reusable",
                "--order",
                "4",
                "--summary",
                "Reusable release prep prompt",
                "--date",
                "20261207",
                "--apply",
                "--json",
            ]
        )
        self.assertEqual(rc, 0, out)
        payload = json.loads(out)
        id6 = payload["data"]["id6"]
        self.assertEqual(payload["data"]["status"], "reusable")
        prompts = self._adopted_prompts()
        self.assertEqual(len(prompts), 1)
        self.assertEqual(prompts[0].parent.name, "reusable")
        self.assertIn("-relprep-04-", prompts[0].name)
        self.assertIn("-custom-prep.prompt.md", prompts[0].name)

        st = _meta.read(id6, project_context=_meta.legacy_context(self.tmp))
        self.assertEqual(st.type, "prompt")
        self.assertEqual(st.status, "reusable")
        self.assertEqual(st.fields.get("prompt_kind"), "session-handoff")
        self.assertEqual(st.fields.get("set"), "relprep")
        self.assertEqual(st.fields.get("order"), 4)
        self.assertEqual(st.fields.get("concerns"), "release readiness")
        self.assertEqual(st.fields.get("targets"), "gpt56high")
        self.assertEqual(st.fields.get("author"), "maintainer")
        self.assertEqual(
            st.fields.get("short_description"), "Reusable release prep prompt"
        )
        self.assertEqual(st.fields.get("created_day"), "2026-12-07")

        rc_chk, out_chk = self._run(["check", "prompts"])
        self.assertEqual(rc_chk, 0, out_chk)

        # Incompatible flag-vs-type combinations refuse with exit 2 and write nothing.
        bad_drop = self._drop("incompat.prompt.md", "# Bad\n\nBody.\n")
        for bad_flags in (
            ["--type", "prompts", "--topic", "perf"],
            ["--type", "prompts", "--model", "gpt56"],
            ["--type", "research", "--concerns", "cache"],
            ["--type", "research", "--targets", "claude"],
            ["--type", "research", "--author", "alice"],
            ["--type", "research", "--status", "reusable"],
            ["--topic", "perf", "--author", "alice"],
        ):
            rc_bad, out_bad = self._run(
                ["adopt", str(bad_drop)] + bad_flags + ["--apply"]
            )
            self.assertEqual(rc_bad, 2, f"{bad_flags}: {out_bad}")
            self.assertIn("incompatible", out_bad.lower(), f"{bad_flags}: {out_bad}")
            self.assertTrue(bad_drop.is_file())
        self.assertEqual(len(self._adopted_prompts()), 1)
        self.assertEqual(self._adopted_files(), [])

    def test_prompt_allow_leaks_records_redacted_override_in_meta_log_only(self):
        from unittest import mock

        from agent_workflows import artifact_meta as _meta

        secret_host = "privatehost" + "99"
        src = self._drop(
            "leaky-task.prompt.md",
            "# Task\n\nYou are auditing.\n"
            + _LEAK_LINE
            + "\n## Deliverable\n\nReport.\n",
        )
        # Without --allow-leaks, refuses before writing.
        rc_ref, out_ref = self._run(["adopt", str(src), "--apply"])
        self.assertEqual(rc_ref, 2, out_ref)
        self.assertEqual(self._adopted_prompts(), [])
        self.assertTrue(src.is_file())

        # Include a token-embedding hostname rule and derived warn rule to verify safe_rule_name redaction.
        fake_report = adopt.LeakReport(
            fail_rules=("home-path", "handle", "hostname:" + secret_host),
            warn_rules=("derived:" + secret_host,),
            fail_locations=(".aw/inbox/leaky-task.prompt.md:4",),
            warn_locations=(".aw/inbox/leaky-task.prompt.md:4",),
            scan_function="leak_sanitizer.scan_text",
        )
        with mock.patch.object(adopt, "scan_drop_for_leaks", return_value=fake_report):
            rc, out = self._run(
                [
                    "adopt",
                    str(src),
                    "--allow-leaks",
                    "--yes",
                    "--actor",
                    "prompt-reviewer",
                    "--apply",
                    "--json",
                ]
            )
        self.assertEqual(rc, 0, out)
        id6 = json.loads(out)["data"]["id6"]
        dest = self._adopted_prompts()[0]
        raw = dest.read_text(encoding="utf-8")
        first_line, body_rest = raw.split("\n", 1)
        self.assertTrue(first_line.startswith("<!-- aw-managed-prompt: "))
        self.assertNotIn("<!-- aw-adopt:", raw)
        self.assertNotIn(_LEAK_USER, first_line)
        self.assertNotIn(secret_host, first_line)
        self.assertIn(_LEAK_LINE, body_rest)

        log_path = self.tmp / ".aw" / "records" / "meta" / f"{id6}.jsonl"
        log_text = log_path.read_text(encoding="utf-8")
        # Zero leaked text or unredacted hostname/derived token anywhere in meta log.
        self.assertNotIn(_LEAK_USER, log_text)
        self.assertNotIn("/home/", log_text)
        self.assertNotIn(secret_host, log_text)
        self.assertIn("hostname:<redacted>", log_text)
        self.assertIn("derived:<redacted>", log_text)
        self.assertIn("prompt-reviewer", log_text)
        self.assertIn(".aw/inbox/leaky-task.prompt.md:4", log_text)

        events = _meta.history(id6, project_context=_meta.legacy_context(self.tmp))
        self.assertEqual(events[0]["op"], "create")
        self.assertIn("leaky-task.prompt.md", events[0]["message"])
        self.assertIn("derived:<redacted>", events[0]["message"])
        note_events = [e for e in events if e.get("op") == "note"]
        self.assertEqual(len(note_events), 1, events)
        self.assertIn("leak-gate override", note_events[0]["message"])
        self.assertIn("home-path", note_events[0]["message"])

    def test_smart_type_suggestion_and_ambiguity_reporting(self):
        # 1. .prompt.md (case-insensitive) -> prompts
        s_ext = adopt.suggest_metadata("Review-Task.PROMPT.MD", "# Review\n\nBody.\n")
        self.assertEqual(s_ext.type, "prompts")
        self.assertEqual(s_ext.kind, "run-once")
        self.assertFalse(s_ext.type_ambiguous)
        self.assertIsNone(s_ext.model)

        # 2. *handoff* -> prompts / session-handoff
        s_ho = adopt.suggest_metadata("session-handoff.md", "# Handoff\n\nContext.\n")
        self.assertEqual(s_ho.type, "prompts")
        self.assertEqual(s_ho.kind, "session-handoff")
        self.assertFalse(s_ho.type_ambiguous)

        # 3. research prompt filename -> prompts / research, model omitted
        s_rp = adopt.suggest_metadata(
            "cache-research-prompt.gpt56.md", "# Research Prompt\n\nBody.\n"
        )
        self.assertEqual(s_rp.type, "prompts")
        self.assertEqual(s_rp.kind, "research")
        self.assertIsNone(s_rp.model)
        self.assertFalse(s_rp.type_ambiguous)

        # 4. Neutral filename + AI-addressed body -> prompts
        ai_body = (
            "# Architecture Audit\n\n"
            "You are a staff engineer reviewing our storage tier.\n\n"
            "## Deliverable\n\n"
            "Return your answer as a markdown table.\n"
        )
        src_ai = self._drop("drop.md", ai_body)
        plan_ai, err_ai = adopt.plan_adoption(repo_root=self.tmp, source=src_ai)
        self.assertIsNone(err_ai)
        assert plan_ai is not None
        self.assertEqual(plan_ai.suggestion.type, "prompts")
        self.assertFalse(plan_ai.suggestion.type_ambiguous)

        # 5. Explicit research-only kind on prompt-named file infers research
        s_exp_r = adopt.suggest_metadata(
            "cache-prompt.md", "# Prompt\n\nBody.\n", kind="research-prompt"
        )
        self.assertEqual(s_exp_r.type, "research")
        self.assertFalse(s_exp_r.type_ambiguous)

        # 6. Explicit prompt-only option on neutral file infers prompts
        s_exp_p = adopt.suggest_metadata(
            "neutral.md", "# Neutral\n\nBody.\n", concerns="security"
        )
        self.assertEqual(s_exp_p.type, "prompts")
        self.assertFalse(s_exp_p.type_ambiguous)

        # 7. Ambiguous neutral drop -> preview reports AMBIGUOUS in human, --json, and --agent
        src_amb = self._drop(
            "notes-drop.md",
            "# General Notes\n\nPlain observations without directives.\n",
        )
        rc_h, out_h = self._run(["adopt", str(src_amb)])
        self.assertEqual(rc_h, 0, out_h)
        self.assertIn("AMBIGUOUS", out_h)
        self.assertIn("prompts", out_h)
        self.assertIn("research", out_h)
        self.assertIn("--type prompts", out_h)

        rc_j, out_j = self._run(["adopt", str(src_amb), "--json"])
        self.assertEqual(rc_j, 0, out_j)
        doc_j = json.loads(out_j)
        self.assertIs(doc_j["data"]["type_ambiguous"], True)
        self.assertEqual(doc_j["data"]["type_alternatives"], ["prompts", "research"])
        self.assertTrue(doc_j["data"]["type_signal"])
        self.assertTrue(
            any(d["rule"] == "adopt.type-ambiguous" for d in doc_j["diagnostics"]),
            doc_j["diagnostics"],
        )

        rc_a, out_a = self._run(["adopt", str(src_amb), "--agent", "--verbose"])
        self.assertEqual(rc_a, 0, out_a)
        rec_a = json.loads([ln for ln in out_a.splitlines() if ln.strip()][0])
        self.assertEqual(rec_a["schema"], "aw.agent/v1")
        self.assertGreaterEqual(rec_a["findings_by_severity"]["warning"], 1)
        amb_diags = [
            d for d in rec_a["diagnostics"] if d["rule"] == "adopt.type-ambiguous"
        ]
        self.assertEqual(len(amb_diags), 1, rec_a["diagnostics"])
        self.assertIn("prompts", amb_diags[0]["detail"])
        self.assertIn("research", amb_diags[0]["detail"])

        # 8. Conflicting research filename + AI-addressed body -> ambiguous
        s_conf = adopt.suggest_metadata("audit-report.md", ai_body)
        self.assertTrue(s_conf.type_ambiguous)
        self.assertEqual(s_conf.type_alternatives, ("prompts", "research"))
        self.assertIn("conflicting", s_conf.type_signal.lower())

    def test_prompt_comment_body_identity_not_adopted_and_already_adopted_prompt_warned(
        self,
    ):
        # 1. Leading aw-managed-prompt comment id6 is reported NOT ADOPTED and a fresh id6 minted.
        drop_id = self._drop(
            "copied.prompt.md",
            "<!-- aw-managed-prompt: id: abc123 | status: pending -->\n# Copied\n\nBody.\n",
        )
        rc, out = self._run(["adopt", str(drop_id)])
        self.assertEqual(rc, 0, out)
        self.assertIn("abc123", out)
        self.assertIn("NOT ADOPTED", out)
        plan, err = adopt.plan_adoption(repo_root=self.tmp, source=drop_id)
        self.assertIsNone(err)
        assert plan is not None
        self.assertIn("abc123", plan.body_identities.prompt_comment_declared)
        self.assertIn("abc123", plan.body_identities.declared)
        self.assertNotEqual(plan.id6, "abc123")

        # Legacy <!-- aw-prompt: ... --> comment is also detected.
        legacy_ids = adopt.scan_body_identities(
            "<!-- aw-prompt: Kind: run-once | Id: def456 -->\n# Legacy\n"
        )
        self.assertEqual(legacy_ids.prompt_comment_declared, ("def456",))
        self.assertIn(
            "def456",
            adopt.scan_declared_identities(
                "<!-- aw-prompt: Kind: run-once | Id: def456 -->\n# Legacy\n"
            ),
        )

        # 2. Already-adopted prompt triggers the same `may already be adopted` warning.
        prompt_body = "# Unique Prompt\n\nYou are reviewing the indexer.\n\n## Task\n\nCheck drift.\n"
        first = self._drop("first-task.prompt.md", prompt_body)
        rc1, out1 = self._run(["adopt", str(first), "--apply", "--json"])
        self.assertEqual(rc1, 0, out1)
        adopted_id = json.loads(out1)["data"]["id6"]

        second = self._drop("second-copy.prompt.md", prompt_body)
        rc2, out2 = self._run(["adopt", str(second)])
        self.assertEqual(rc2, 0, out2)
        self.assertIn("may already be adopted", out2)
        self.assertIn(adopted_id, out2)

        # 3. Legacy pre-id6 prompt filename (parsed via fallback from leading comment) also warns.
        legacy_dir = self.tmp / ".aw" / "records" / "prompts" / "executed"
        legacy_dir.mkdir(parents=True, exist_ok=True)
        legacy_body = "# Legacy Staged Prompt\n\nUnique legacy prompt instructions.\n"
        (legacy_dir / "20260910-1200-01-legacy-staged.prompt.md").write_text(
            "<!-- aw-prompt: Kind: run-once | Id: leg999 -->\n" + legacy_body,
            encoding="utf-8",
        )
        found_legacy = adopt.find_already_adopted(self.tmp, legacy_body)
        self.assertIsNotNone(found_legacy)
        assert found_legacy is not None
        self.assertEqual(found_legacy.id6, "leg999")
        self.assertEqual(found_legacy.reason, "identical-body")

    def test_prompt_rollback_on_refresh_and_note_append_failures(self):
        from unittest import mock

        from agent_workflows import artifact_meta as _meta

        # 1. Rollback on refresh_index failure removes destination + newly created meta log.
        src = self._drop("rollback.prompt.md", "# Rollback\n\nYou are testing.\n")
        plan, err = adopt.plan_adoption(repo_root=self.tmp, source=src)
        self.assertIsNone(err)
        assert plan is not None
        log_path = self.tmp / ".aw" / "records" / "meta" / f"{plan.id6}.jsonl"

        def _boom(_root: Path) -> str:
            raise RuntimeError("injected prompt refresh failure")

        res, apply_err = adopt.apply_adoption(
            plan, repo_root=self.tmp, refresh_index=_boom
        )
        self.assertIsNone(res)
        self.assertIsNotNone(apply_err)
        assert apply_err is not None
        self.assertIn("rolled the destination back", apply_err)
        self.assertFalse(plan.destination.exists())
        self.assertFalse(log_path.exists())
        self.assertTrue(src.is_file())

        # 2. Rollback when note append returns committed=False removes destination + newly created log.
        leaky_src = self._drop(
            "note-fail.prompt.md",
            "# Leaky\n\n" + _LEAK_LINE + "\n",
        )
        plan_l, err_l = adopt.plan_adoption(
            repo_root=self.tmp,
            source=leaky_src,
            allow_leaks=True,
            override_actor="tester",
        )
        self.assertIsNone(err_l)
        assert plan_l is not None
        self.assertEqual(len(plan_l.meta_notes), 1)
        log_l = self.tmp / ".aw" / "records" / "meta" / f"{plan_l.id6}.jsonl"

        real_append = _meta.append

        def _fail_note_append(id6, events, **kw):
            if any(ev.get("op") == "note" for ev in events):
                return {"committed": False, "error": "injected note append refusal"}
            return real_append(id6, events, **kw)

        with mock.patch.object(_meta, "append", side_effect=_fail_note_append):
            res_l, apply_err_l = adopt.apply_adoption(plan_l, repo_root=self.tmp)
        self.assertIsNone(res_l)
        self.assertIsNotNone(apply_err_l)
        assert apply_err_l is not None
        self.assertIn("injected note append refusal", apply_err_l)
        self.assertFalse(plan_l.destination.exists())
        self.assertFalse(log_l.exists())
        self.assertTrue(leaky_src.is_file())


class RetypeRecoveryTests(_AdoptRepo):
    """Wrong-type recovery (`aw adopt <records-path> --retype --type <dest>`)."""

    VERBATIM_DROP = (
        "# Retype Audit \u2014 Exact Body\n"
        "\n"
        "You are verifying a retyped artifact with an em dash \u2014 and trailing spaces.   \n"
        "\ttab-indented line\n"
        "\n"
        "## Deliverable\n"
        "\n"
        "Final line with no trailing newline"
    )

    def test_retype_research_to_prompts_preview_apply_and_eviction(self):
        from agent_workflows import artifact_meta as _meta

        src = self._drop("audit-cache.prompt.md", self.VERBATIM_DROP)
        original_bytes = src.read_bytes()

        # Mis-file into research first.
        rc_init, out_init = self._run(
            [
                "adopt",
                str(src),
                "--type",
                "research",
                "--set",
                "rtset",
                "--slug",
                "audit-cache",
                "--apply",
                "--json",
            ]
        )
        self.assertEqual(rc_init, 0, out_init)
        old_id6 = json.loads(out_init)["data"]["id6"]
        research_files = self._adopted_files()
        self.assertEqual(len(research_files), 1, research_files)
        old_path = research_files[0]
        old_log = self.tmp / ".aw" / "records" / "meta" / f"{old_id6}.jsonl"
        self.assertTrue(old_log.is_file())

        # Materialize index.db before retype so eviction from SQLite is proven.
        ctx = _meta.legacy_context(self.tmp)
        q_before = _meta.query(project_context=ctx)
        self.assertIn(old_id6, {r.id6 for r in q_before.rows})
        self.assertTrue((Path(ctx.logical_roots["state"]) / "index.db").is_file())

        # Preview (human + json) writes nothing and reports retype details and old_log deletion.
        rc_prev, out_prev = self._run(
            ["adopt", str(old_path), "--retype", "--type", "prompts"]
        )
        self.assertEqual(rc_prev, 0, out_prev)
        self.assertIn("would retype", out_prev)
        self.assertIn(f"research {old_id6} -> prompts", out_prev)
        self.assertIn("remove old metadata log:", out_prev)
        self.assertIn("re-run with --apply to retype", out_prev)
        self.assertNotIn("may already be adopted", out_prev)
        self.assertTrue(old_path.is_file())
        self.assertTrue(old_log.is_file())
        self.assertEqual(self._adopted_prompts(), [])

        rc_pj, out_pj = self._run(
            ["adopt", str(old_path), "--retype", "--type", "prompts", "--json"]
        )
        self.assertEqual(rc_pj, 0, out_pj)
        pdoc = json.loads(out_pj)
        self.assertIs(pdoc["data"]["retype"], True)
        self.assertEqual(pdoc["data"]["old_type"], "research")
        self.assertEqual(pdoc["data"]["old_id6"], old_id6)
        self.assertNotEqual(pdoc["data"]["id6"], old_id6)
        self.assertEqual(pdoc["data"]["slug"], "audit-cache")
        self.assertEqual(pdoc["data"]["set"], "rtset")
        change_pairs = {(c["path"], c["kind"]) for c in pdoc["changes"]}
        self.assertIn(
            (old_path.relative_to(self.tmp).as_posix(), "delete"), change_pairs
        )
        self.assertIn(
            (old_log.relative_to(self.tmp).as_posix(), "delete"), change_pairs
        )
        self.assertIn(
            (f".aw/records/meta/{pdoc['data']['id6']}.jsonl", "create"), change_pairs
        )

        # Apply the retype.
        rc_app, out_app = self._run(
            [
                "adopt",
                str(old_path),
                "--retype",
                "--type",
                "prompts",
                "--apply",
                "--json",
            ]
        )
        self.assertEqual(rc_app, 0, out_app)
        adoc = json.loads(out_app)
        new_id6 = adoc["data"]["id6"]
        self.assertNotEqual(new_id6, old_id6)
        self.assertIs(adoc["data"]["retype"], True)
        self.assertIs(adoc["data"]["old_log_removed"], True)

        # Old file and old metadata log are removed.
        self.assertFalse(old_path.exists())
        self.assertFalse(old_log.exists())
        self.assertEqual(self._adopted_files(), [])

        # New prompt preserves line 1 comment and exact verbatim dropped body with zero aw-adopt blockquote.
        prompts = self._adopted_prompts()
        self.assertEqual(len(prompts), 1, prompts)
        dest = prompts[0]
        self.assertIn("-rtset-", dest.name)
        self.assertIn("-audit-cache.prompt.md", dest.name)
        raw_bytes = dest.read_bytes()
        first_nl = raw_bytes.index(b"\n")
        line1 = raw_bytes[:first_nl].decode("utf-8")
        rest = raw_bytes[first_nl + 1 :]
        self.assertTrue(line1.startswith("<!-- aw-managed-prompt: "), line1)
        self.assertIn(new_id6, line1)
        self.assertEqual(rest, original_bytes)
        self.assertNotIn(b"<!-- aw-adopt:", raw_bytes)

        # Metadata log records retype provenance from old_id6 and original filename.
        events = _meta.history(new_id6, project_context=ctx)
        self.assertIn(f"retyped from research {old_id6}", events[0].get("message", ""))
        self.assertIn("audit-cache.prompt.md", events[0].get("message", ""))

        # Cache immediately reflects eviction of old_id6 and indexing of new_id6.
        q_after = _meta.query(project_context=ctx)
        ids_after = {r.id6 for r in q_after.rows}
        self.assertNotIn(old_id6, ids_after)
        self.assertIn(new_id6, ids_after)

        # aw check prompts and aw check meta both pass cleanly.
        rc_cp, out_cp = self._run(["check", "prompts"])
        self.assertEqual(rc_cp, 0, out_cp)
        rc_cm, out_cm = self._run(["check", "meta"])
        self.assertEqual(rc_cm, 0, out_cm)

    def test_retype_research_with_leak_override_strips_both_adopt_blocks(self):
        # Verify both <!-- aw-adopt: provenance --> and <!-- aw-adopt: leak-gate override -->
        # are stripped cleanly when retyping a --allow-leaks research doc to prompts.
        body = "# Leaky Prompt\n\n" + _LEAK_LINE + "\n\n## Deliverable\n\nDone.\n"
        src = self._drop("leaky-audit.prompt.md", body)
        rc1, out1 = self._run(
            [
                "adopt",
                str(src),
                "--type",
                "research",
                "--allow-leaks",
                "--yes",
                "--actor",
                "tester",
                "--apply",
            ]
        )
        self.assertEqual(rc1, 0, out1)
        old_path = self._adopted_files()[0]
        self.assertIn(
            "<!-- aw-adopt: leak-gate override -->",
            old_path.read_text(encoding="utf-8"),
        )

        rc2, out2 = self._run(
            [
                "adopt",
                str(old_path),
                "--retype",
                "--type",
                "prompts",
                "--allow-leaks",
                "--yes",
                "--actor",
                "tester",
                "--apply",
            ]
        )
        self.assertEqual(rc2, 0, out2)
        dest = self._adopted_prompts()[0]
        raw = dest.read_bytes().decode("utf-8")
        first_nl = raw.index("\n")
        self.assertEqual(raw[first_nl + 1 :], body)
        self.assertNotIn("<!-- aw-adopt:", raw)

    def test_retype_prompts_to_research_preview_apply_and_checks(self):
        from agent_workflows import artifact_meta as _meta

        src = self._drop("findings-report.md", self.VERBATIM_DROP)
        original_bytes = src.read_bytes()

        # Mis-file into prompts first.
        rc_init, out_init = self._run(
            [
                "adopt",
                str(src),
                "--type",
                "prompts",
                "--set",
                "findset",
                "--slug",
                "findings-report",
                "--apply",
                "--json",
            ]
        )
        self.assertEqual(rc_init, 0, out_init)
        old_id6 = json.loads(out_init)["data"]["id6"]
        old_path = self._adopted_prompts()[0]
        old_log = self.tmp / ".aw" / "records" / "meta" / f"{old_id6}.jsonl"
        self.assertTrue(old_log.is_file())

        ctx = _meta.legacy_context(self.tmp)
        self.assertIn(old_id6, {r.id6 for r in _meta.query(project_context=ctx).rows})

        # Preview writes nothing.
        rc_prev, out_prev = self._run(
            ["adopt", str(old_path), "--retype", "--type", "research"]
        )
        self.assertEqual(rc_prev, 0, out_prev)
        self.assertIn("would retype", out_prev)
        self.assertIn(f"prompts {old_id6} -> research", out_prev)
        self.assertTrue(old_path.is_file())
        self.assertEqual(self._adopted_files(), [])

        # Apply retype to research.
        rc_app, out_app = self._run(
            [
                "adopt",
                str(old_path),
                "--retype",
                "--type",
                "research",
                "--apply",
                "--json",
            ]
        )
        self.assertEqual(rc_app, 0, out_app)
        adoc = json.loads(out_app)
        new_id6 = adoc["data"]["id6"]
        self.assertNotEqual(new_id6, old_id6)
        self.assertIs(adoc["data"]["old_log_removed"], True)

        self.assertFalse(old_path.exists())
        self.assertFalse(old_log.exists())
        self.assertEqual(self._adopted_prompts(), [])

        rfiles = self._adopted_files()
        self.assertEqual(len(rfiles), 1, rfiles)
        dest = rfiles[0]
        self.assertIn("-findset-", dest.name)
        self.assertIn("-findings-report.", dest.name)
        adopted_text = dest.read_bytes().decode("utf-8")
        self.assertIn("<!-- aw-adopt: provenance -->", adopted_text)
        self.assertIn(f"retyped from prompts {old_id6}", adopted_text)
        self.assertIn("Original filename: `findings-report.md`.", adopted_text)
        self.assertTrue(
            adopted_text.endswith(original_bytes.decode("utf-8")),
            "verbatim original body must follow the research provenance block",
        )

        ids_after = {r.id6 for r in _meta.query(project_context=ctx).rows}
        self.assertNotIn(old_id6, ids_after)
        self.assertIn(new_id6, ids_after)

        rc_cr, out_cr = self._run(["check", "research"])
        self.assertEqual(rc_cr, 0, out_cr)
        rc_cm, out_cm = self._run(["check", "meta"])
        self.assertEqual(rc_cm, 0, out_cm)

    def test_retype_prompts_to_research_preserves_spaced_original_filename(self):
        src = self._drop("notes on caching prompt.md", "# Notes\n\nBody.\n")
        rc1, out1 = self._run(
            ["adopt", str(src), "--type", "prompts", "--apply", "--json"]
        )
        self.assertEqual(rc1, 0, out1)
        old_path = self._adopted_prompts()[0]

        rc2, out2 = self._run(
            [
                "adopt",
                str(old_path),
                "--retype",
                "--type",
                "research",
                "--apply",
                "--json",
            ]
        )
        self.assertEqual(rc2, 0, out2)
        dest = self._adopted_files()[0]
        self.assertIn(
            "Original filename: `notes on caching prompt.md`.",
            dest.read_text(encoding="utf-8"),
        )

    def test_retype_rollback_on_refresh_index_failure_keeps_old_record_and_log(self):
        src = self._drop("rollback-retype.prompt.md", "# Rollback\n\nBody.\n")
        rc1, out1 = self._run(
            ["adopt", str(src), "--type", "research", "--apply", "--json"]
        )
        self.assertEqual(rc1, 0, out1)
        old_id6 = json.loads(out1)["data"]["id6"]
        old_path = self._adopted_files()[0]
        old_log = self.tmp / ".aw" / "records" / "meta" / f"{old_id6}.jsonl"
        old_bytes = old_path.read_bytes()
        old_log_bytes = old_log.read_bytes()

        plan, err = adopt.plan_adoption(
            repo_root=self.tmp,
            source=old_path,
            type_="prompts",
            retype=True,
        )
        self.assertIsNone(err)
        assert plan is not None
        self.assertTrue(plan.retype)
        new_log = self.tmp / ".aw" / "records" / "meta" / f"{plan.id6}.jsonl"

        def _boom(_root: Path) -> str:
            raise RuntimeError("injected retype refresh failure")

        res, apply_err = adopt.apply_adoption(
            plan, repo_root=self.tmp, refresh_index=_boom
        )
        self.assertIsNone(res)
        self.assertIsNotNone(apply_err)
        assert apply_err is not None
        self.assertIn("index refresh failed", apply_err)

        # New destination and new log rolled back; original file and old log untouched.
        self.assertFalse(plan.destination.exists())
        self.assertFalse(new_log.exists())
        self.assertTrue(old_path.is_file())
        self.assertTrue(old_log.is_file())
        self.assertEqual(old_path.read_bytes(), old_bytes)
        self.assertEqual(old_log.read_bytes(), old_log_bytes)

    def test_retype_refusals_exit_2_without_writing(self):
        # Seed one research record and one inbox drop.
        drop = self._drop("seed.md", "# Seed\n\nBody.\n")
        rc_seed, out_seed = self._run(
            ["adopt", str(drop), "--type", "research", "--apply", "--json"]
        )
        self.assertEqual(rc_seed, 0, out_seed)
        old_id6 = json.loads(out_seed)["data"]["id6"]
        old_path = self._adopted_files()[0]
        old_log = self.tmp / ".aw" / "records" / "meta" / f"{old_id6}.jsonl"

        # 1. --retype without --type
        rc1, out1 = self._run(["adopt", str(old_path), "--retype", "--apply"])
        self.assertEqual(rc1, 2, out1)
        self.assertIn("requires an explicit --type", out1)

        # 2. --retype with --type equal to current type
        rc2, out2 = self._run(
            ["adopt", str(old_path), "--retype", "--type", "research", "--apply"]
        )
        self.assertEqual(rc2, 2, out2)
        self.assertIn("already a 'research' record", out2)

        # 3. --retype on an inbox path
        inbox_drop = self._drop("still-in-inbox.md", "# Inbox\n\nBody.\n")
        rc3, out3 = self._run(
            ["adopt", str(inbox_drop), "--retype", "--type", "prompts", "--apply"]
        )
        self.assertEqual(rc3, 2, out3)
        self.assertIn("inbox path", out3)

        # 4. --retype on a non-records path and README.md / ephemeral lane
        outside = self.tmp / "notes.md"
        outside.write_text("# Outside\n", encoding="utf-8")
        rc4, out4 = self._run(
            ["adopt", str(outside), "--retype", "--type", "prompts", "--apply"]
        )
        self.assertEqual(rc4, 2, out4)
        self.assertIn("outside supported records trees", out4)

        readme = self.research / "README.md"
        readme.write_text("# Research README\n", encoding="utf-8")
        rc4b, out4b = self._run(
            ["adopt", str(readme), "--retype", "--type", "prompts", "--apply"]
        )
        self.assertEqual(rc4b, 2, out4b)
        self.assertIn("README.md", out4b)

        local_prompt = self.tmp / ".aw" / "records" / "prompts" / "local" / "draft.md"
        local_prompt.parent.mkdir(parents=True, exist_ok=True)
        local_prompt.write_text("# Local\n", encoding="utf-8")
        rc4c, out4c = self._run(
            ["adopt", str(local_prompt), "--retype", "--type", "research", "--apply"]
        )
        self.assertEqual(rc4c, 2, out4c)
        self.assertIn("ephemeral lane", out4c)

        # 5. Ephemeral runs/ mention and alphanumeric substring do NOT falsely refuse.
        runs_note = self.tmp / ".aw" / "records" / "runs" / "run-1" / "notes.md"
        runs_note.parent.mkdir(parents=True, exist_ok=True)
        runs_note.write_text(f"Saw {old_id6} in a run.\n", encoding="utf-8")
        other_plan = (
            self.tmp
            / ".aw"
            / "records"
            / "plans"
            / "pending"
            / "20261207-other-01-zzz999-unrelated.ipd.md"
        )
        other_plan.parent.mkdir(parents=True, exist_ok=True)
        other_plan.write_text(
            f"# Plan\n\nContains substring x{old_id6}y only.\n", encoding="utf-8"
        )
        rc_ok_prev, out_ok_prev = self._run(
            ["adopt", str(old_path), "--retype", "--type", "prompts"]
        )
        self.assertEqual(rc_ok_prev, 0, out_ok_prev)

        # 6. Real citation in another tracked .md artifact refuses fail-closed and names citing path.
        other_plan.write_text(
            f"# Plan\n\nDepends on research `{old_id6}`.\n", encoding="utf-8"
        )
        rc5, out5 = self._run(
            ["adopt", str(old_path), "--retype", "--type", "prompts", "--apply"]
        )
        self.assertEqual(rc5, 2, out5)
        self.assertIn("cited by", out5)
        self.assertIn("20261207-other-01-zzz999-unrelated.ipd.md", out5)

        # 7. Citation in another meta/*.jsonl log also refuses fail-closed.
        other_plan.unlink()
        other_log = self.tmp / ".aw" / "records" / "meta" / "zzz999.jsonl"
        other_log.write_text(
            json.dumps({"op": "note", "message": f"references {old_id6}"}) + "\n",
            encoding="utf-8",
        )
        rc6, out6 = self._run(
            ["adopt", str(old_path), "--retype", "--type", "prompts", "--apply"]
        )
        self.assertEqual(rc6, 2, out6)
        self.assertIn("cited by", out6)
        self.assertIn("zzz999.jsonl", out6)

        # No writes occurred across all refusals.
        self.assertTrue(old_path.is_file())
        self.assertTrue(old_log.is_file())
        self.assertEqual(self._adopted_prompts(), [])


class AllocationLockTests(_AdoptRepo):
    """Cross-worktree allocation lock semantics for ``aw adopt`` (spec 76yeh-wib20 R3.3-R3.5, AC-5)."""

    @staticmethod
    def _alloc_lock_path(repo_root: Path) -> Path:
        home_root = ipd_lifecycle.home_state_project_root(repo_root)
        control_root = (
            home_root
            if home_root is not None
            else ipd_lifecycle.checkout_control_root(repo_root)
        )
        return control_root / "state" / "runtime" / "locks" / "artifact_id_alloc.lock"

    @staticmethod
    def _probe_lock_busy_from_thread(lock_path: Path) -> bool:
        """Probe ``lock_path`` from a helper thread without mutating absent lock files."""
        if not lock_path.exists():
            return False
        busy: list[bool] = []
        errors: list[BaseException] = []

        def _worker() -> None:
            try:
                try:
                    handle = platform_lock.acquire(lock_path)
                except platform_lock.LockBusy:
                    busy.append(True)
                    return
                handle.release()
                busy.append(False)
            except BaseException as exc:  # pragma: no cover - defensive
                errors.append(exc)

        thread = threading.Thread(target=_worker)
        thread.start()
        thread.join(timeout=5.0)
        if errors:
            raise errors[0]
        if not busy:
            raise AssertionError("lock probe thread did not finish")
        return busy[0]

    def _seed_research_record_without_alloc_lock(
        self, repo_root: Path, art_id: str = "abc123", slug: str = "seed-note"
    ) -> tuple[Path, Path]:
        rel_dest = f"research/20261209-seed-01-{art_id}-{slug}.research-report.md"
        ctx = artifact_meta.legacy_context(repo_root)
        res = artifact_meta.create(
            art_id,
            "research",
            {
                "created": "2026-12-09",
                "set": "seed",
                "order": 1,
                "topic": [],
                "model": None,
                "research_kind": "research-report",
                "status": "todo",
                "outcome": "none-yet",
                "summary": "Seed note",
                "consumed_by": [],
            },
            "# Seed Note\n\nBody.\n",
            destination=rel_dest,
            dry_run=False,
            overwrite=True,
            project_context=ctx,
            actor={"tool": "test"},
        )
        self.assertTrue(res.get("committed"), res)
        rec_path = repo_root / ".aw" / "records" / rel_dest
        log_path = repo_root / ".aw" / "records" / "meta" / f"{art_id}.jsonl"
        return rec_path, log_path

    def test_adopt_apply_holds_lock_across_plan_and_apply(self) -> None:
        lock_path = self._alloc_lock_path(self.tmp)
        orig_plan = adopt.plan_adoption
        orig_apply = adopt.apply_adoption

        def _run_with_probes(argv: list[str]) -> list[tuple[str, bool]]:
            phases: list[tuple[str, bool]] = []

            def _spy_plan(*args, **kwargs):
                phases.append(("plan", self._probe_lock_busy_from_thread(lock_path)))
                return orig_plan(*args, **kwargs)

            def _spy_apply(*args, **kwargs):
                phases.append(("apply", self._probe_lock_busy_from_thread(lock_path)))
                return orig_apply(*args, **kwargs)

            with (
                mock.patch.object(adopt, "plan_adoption", side_effect=_spy_plan),
                mock.patch.object(adopt, "apply_adoption", side_effect=_spy_apply),
            ):
                rc, out = self._run(argv)
            self.assertEqual(rc, 0, out)
            handle = platform_lock.acquire(lock_path)
            handle.release()
            return phases

        # 1. Research adoption
        res_drop = self._drop("lock-research-report.md", "# Research Lock\n\nBody.\n")
        res_phases = _run_with_probes(
            ["adopt", str(res_drop), "--type", "research", "--apply"]
        )
        self.assertEqual(res_phases, [("plan", True), ("apply", True)])

        # 2. Prompts adoption
        prm_drop = self._drop(
            "lock-prompt.md",
            "# Prompt Lock\n\n## Instructions\n\nYou are an auditor.\n",
        )
        prm_phases = _run_with_probes(
            ["adopt", str(prm_drop), "--type", "prompts", "--apply"]
        )
        self.assertEqual(prm_phases, [("plan", True), ("apply", True)])

        # 3. Retype adoption (research -> prompts)
        adopted_research = self._adopted_files()[0]
        retype_phases = _run_with_probes(
            ["adopt", str(adopted_research), "--retype", "--type", "prompts", "--apply"]
        )
        self.assertEqual(retype_phases, [("plan", True), ("apply", True)])

    def test_adopt_lock_timeout_refuses_exit_2_without_writing(self) -> None:
        lock_path = self._alloc_lock_path(self.tmp)
        old_path, old_log = self._seed_research_record_without_alloc_lock(
            self.tmp, art_id="abc123", slug="retype-seed"
        )
        old_bytes = old_path.read_bytes()
        old_log_bytes = old_log.read_bytes()
        meta_dir = self.tmp / ".aw" / "records" / "meta"
        initial_logs = sorted(p.name for p in meta_dir.glob("*.jsonl"))

        res_drop = self._drop("timeout-research.md", "# Timeout Research\n\nBody.\n")
        res_drop_bytes = res_drop.read_bytes()
        prm_drop = self._drop(
            "timeout-prompt.md",
            "# Timeout Prompt\n\n## Instructions\n\nYou are an auditor.\n",
        )
        prm_drop_bytes = prm_drop.read_bytes()

        lock_path.parent.mkdir(parents=True, exist_ok=True)
        orig_lock = artifact_core.artifact_allocation_lock
        handle = platform_lock.acquire(lock_path)
        try:
            with mock.patch.object(
                artifact_core,
                "artifact_allocation_lock",
                side_effect=lambda root, **kw: orig_lock(root, timeout=0.05),
            ):
                # 1. Research human mode
                rc_h, out_h = self._run(
                    ["adopt", str(res_drop), "--type", "research", "--apply"]
                )
                self.assertEqual(rc_h, 2, out_h)
                self.assertIn("timed out", out_h.lower())
                self.assertIn("artifact allocation lock", out_h.lower())

                # 2. Research --json mode
                rc_r, out_r = self._run(
                    ["adopt", str(res_drop), "--type", "research", "--apply", "--json"]
                )
                self.assertEqual(rc_r, 2, out_r)
                payload_r = json.loads(out_r)
                self.assertEqual(payload_r["status"], "cannot-run")
                self.assertIn("timed out", payload_r["summary"].lower())

                # 3. Prompts --json mode
                rc_p, out_p = self._run(
                    ["adopt", str(prm_drop), "--type", "prompts", "--apply", "--json"]
                )
                self.assertEqual(rc_p, 2, out_p)
                payload_p = json.loads(out_p)
                self.assertEqual(payload_p["status"], "cannot-run")
                self.assertIn("timed out", payload_p["summary"].lower())

                # 4. --retype --json mode
                rc_rt, out_rt = self._run(
                    [
                        "adopt",
                        str(old_path),
                        "--retype",
                        "--type",
                        "prompts",
                        "--apply",
                        "--json",
                    ]
                )
                self.assertEqual(rc_rt, 2, out_rt)
                payload_rt = json.loads(out_rt)
                self.assertEqual(payload_rt["status"], "cannot-run")
                self.assertIn("timed out", payload_rt["summary"].lower())
        finally:
            handle.release()

        # Zero destination files or new metadata logs written; all originals untouched.
        self.assertEqual(self._adopted_files(), [old_path])
        self.assertEqual(self._adopted_prompts(), [])
        self.assertEqual(sorted(p.name for p in meta_dir.glob("*.jsonl")), initial_logs)
        self.assertEqual(res_drop.read_bytes(), res_drop_bytes)
        self.assertEqual(prm_drop.read_bytes(), prm_drop_bytes)
        self.assertEqual(old_path.read_bytes(), old_bytes)
        self.assertEqual(old_log.read_bytes(), old_log_bytes)

    def test_adopt_preview_is_lock_free_and_writes_no_lock_file(self) -> None:
        lock_path = self._alloc_lock_path(self.tmp)
        old_path, _old_log = self._seed_research_record_without_alloc_lock(
            self.tmp, art_id="abc123", slug="preview-seed"
        )
        res_drop = self._drop("preview-research.md", "# Preview Research\n\nBody.\n")
        prm_drop = self._drop(
            "preview-prompt.md",
            "# Preview Prompt\n\n## Instructions\n\nYou are an auditor.\n",
        )
        self.assertFalse(lock_path.exists())

        # Bare previews write no lock file for research, prompts, or --retype.
        for argv in (
            ["adopt", str(res_drop), "--type", "research"],
            ["adopt", str(prm_drop), "--type", "prompts"],
            ["adopt", str(old_path), "--retype", "--type", "prompts"],
        ):
            rc, out = self._run(argv)
            self.assertEqual(rc, 0, out)
            self.assertFalse(
                lock_path.exists(), f"preview created lock file for {argv}"
            )

        # Holding the allocation lock externally must not block any preview.
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        handle = platform_lock.acquire(lock_path)
        try:
            for argv in (
                ["adopt", str(res_drop), "--type", "research"],
                ["adopt", str(prm_drop), "--type", "prompts"],
                ["adopt", str(old_path), "--retype", "--type", "prompts"],
            ):
                rc, out = self._run(argv)
                self.assertEqual(rc, 0, out)
        finally:
            handle.release()

    @pytest.mark.core
    def test_adopt_pre_lock_refusals_do_not_acquire_lock(self) -> None:
        lock_path = self._alloc_lock_path(self.tmp)
        drop1 = self._drop("prelock-one.md", f"# One\n\n{_LEAK_LINE}\n")
        drop2 = self._drop("prelock-two.md", "# Two\n\nBody.\n")

        lock_path.parent.mkdir(parents=True, exist_ok=True)
        orig_lock = artifact_core.artifact_allocation_lock
        handle = platform_lock.acquire(lock_path)
        try:
            with (
                mock.patch.object(
                    artifact_core,
                    "artifact_allocation_lock",
                    side_effect=lambda root, **kw: orig_lock(root, timeout=0.05),
                ),
                mock.patch.object(
                    adopt, "leak_gate_is_interactive", return_value=False
                ),
            ):
                rc0, out0 = self._run(["adopt", "--apply"])
                self.assertEqual(rc0, 2, out0)
                self.assertIn("single inbox path is required", out0.lower())
                self.assertNotIn("timed out", out0.lower())

                rc2, out2 = self._run(["adopt", str(drop1), str(drop2), "--apply"])
                self.assertEqual(rc2, 2, out2)
                self.assertIn("refusing 2 paths", out2.lower())
                self.assertNotIn("timed out", out2.lower())

                rc_leak, out_leak = self._run(
                    ["adopt", str(drop1), "--allow-leaks", "--apply"]
                )
                self.assertEqual(rc_leak, 2, out_leak)
                self.assertIn("--allow-leaks needs a human", out_leak.lower())
                self.assertNotIn("timed out", out_leak.lower())
        finally:
            handle.release()

    def test_adopt_apply_releases_lock_on_plan_refusal_and_apply_error(self) -> None:
        lock_path = self._alloc_lock_path(self.tmp)

        # 1. plan_adoption refusal (fail-severity leak without --allow-leaks)
        leak_drop = self._drop("leaky-drop.md", f"# Leaky\n\n{_LEAK_LINE}\n")
        rc_plan, out_plan = self._run(
            ["adopt", str(leak_drop), "--type", "research", "--apply"]
        )
        self.assertEqual(rc_plan, 2, out_plan)
        self.assertIn("leak sanitizer", out_plan.lower())
        handle = platform_lock.acquire(lock_path)
        handle.release()

        # 2. apply_adoption refusal (existing destination without --overwrite)
        clean_drop = self._drop("collision-drop.md", "# Clean\n\nBody.\n")
        orig_apply = adopt.apply_adoption

        def _precreate_destination(plan, *args, **kwargs):
            plan.destination.parent.mkdir(parents=True, exist_ok=True)
            plan.destination.write_text("# Pre-existing\n", encoding="utf-8")
            return orig_apply(plan, *args, **kwargs)

        with mock.patch.object(
            adopt, "apply_adoption", side_effect=_precreate_destination
        ):
            rc_apply, out_apply = self._run(
                ["adopt", str(clean_drop), "--type", "research", "--apply"]
            )
        self.assertEqual(rc_apply, 2, out_apply)
        self.assertIn("refusing to overwrite existing path", out_apply.lower())
        self.assertTrue(clean_drop.is_file())
        handle = platform_lock.acquire(lock_path)
        handle.release()

    def test_linked_git_worktrees_concurrent_adopt_apply_avoid_duplicate_id(
        self,
    ) -> None:
        for dest_type in ("research", "prompts"):
            with self.subTest(dest_type=dest_type):
                base = Path(tempfile.mkdtemp(prefix=f"aw_test_adopt_wt_{dest_type}_"))
                self.addCleanup(lambda p=base: shutil.rmtree(p, ignore_errors=True))

                main_wt = base / "main"
                for sub in (
                    ".aw/config",
                    ".aw/state",
                    ".aw/inbox",
                    ".aw/records/meta",
                    ".aw/records/research",
                    ".aw/records/prompts/pending",
                    ".aw/records/specs/draft",
                ):
                    (main_wt / sub).mkdir(parents=True, exist_ok=True)

                (main_wt / ".aw" / "config" / "project.json").write_text(
                    json.dumps(
                        {
                            "metadata_schema": 2,
                            "records_backend": "repository",
                            "placements": {"records": "target-tracked"},
                            "artifact_ids": {"issuance_mode": "id10"},
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )

                subprocess.run(
                    ["git", "init", "-q", "."],
                    cwd=str(main_wt),
                    check=True,
                    capture_output=True,
                )
                subprocess.run(
                    ["git", "config", "user.email", "test@example.com"],
                    cwd=str(main_wt),
                    check=True,
                    capture_output=True,
                )
                subprocess.run(
                    ["git", "config", "user.name", "Test User"],
                    cwd=str(main_wt),
                    check=True,
                    capture_output=True,
                )

                artifact_meta.create(
                    "99mu2h",
                    "spec",
                    {"title": "Baseline", "set": "base-set", "status": "draft"},
                    "# Baseline\n",
                    destination="specs/draft/20261209-base-set-01-99mu2h-baseline.spec.md",
                    project_context=artifact_meta.legacy_context(main_wt),
                )
                subprocess.run(
                    ["git", "-C", str(main_wt), "add", ".aw"],
                    check=True,
                    capture_output=True,
                )
                subprocess.run(
                    ["git", "-C", str(main_wt), "commit", "-q", "-m", "baseline"],
                    check=True,
                    capture_output=True,
                )

                linked_wt = base / "linked"
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(main_wt),
                        "worktree",
                        "add",
                        "-b",
                        "lane-a",
                        str(linked_wt),
                        "HEAD",
                    ],
                    check=True,
                    capture_output=True,
                )

                # Materialize stale index.db in both worktrees before concurrent adoption.
                artifact_meta.query(
                    project_context=artifact_meta.legacy_context(main_wt)
                )
                artifact_meta.query(
                    project_context=artifact_meta.legacy_context(linked_wt)
                )
                self.assertTrue((main_wt / ".aw" / "state" / "index.db").is_file())
                self.assertTrue((linked_wt / ".aw" / "state" / "index.db").is_file())

                (linked_wt / ".aw" / "inbox").mkdir(parents=True, exist_ok=True)
                main_drop = main_wt / ".aw" / "inbox" / "main-drop.md"
                linked_drop = linked_wt / ".aw" / "inbox" / "linked-drop.md"
                if dest_type == "prompts":
                    main_drop.write_text(
                        "# Main Prompt\n\n## Instructions\n\nYou are reviewer A.\n",
                        encoding="utf-8",
                    )
                    linked_drop.write_text(
                        "# Linked Prompt\n\n## Instructions\n\nYou are reviewer B.\n",
                        encoding="utf-8",
                    )
                else:
                    main_drop.write_text(
                        "# Main Research\n\nMain body.\n", encoding="utf-8"
                    )
                    linked_drop.write_text(
                        "# Linked Research\n\nLinked body.\n", encoding="utf-8"
                    )

                tls = threading.local()
                orig_draw = artifact_core._draw_id10_candidate
                orig_create = artifact_meta.create
                barrier = threading.Barrier(2)

                def _draw_for_thread(rng):
                    seq = getattr(tls, "candidates", None)
                    if seq is not None:
                        cand = next(seq, None)
                        if cand is not None:
                            return cand
                    return orig_draw(rng)

                def _delayed_create(*args, **kwargs):
                    if not kwargs.get("dry_run", False):
                        time.sleep(0.05)
                    return orig_create(*args, **kwargs)

                def _worker(
                    wt_root: Path, drop_path: Path, slug: str, fallback_id: str
                ) -> int:
                    tls.candidates = iter(["43bim-tox82", fallback_id])
                    ns = argparse.Namespace(
                        dir=str(wt_root),
                        paths=[str(drop_path)],
                        type=dest_type,
                        slug=slug,
                        set="concur",
                        summary=f"Concurrent {slug}",
                        date="20261209",
                        apply=True,
                        overwrite=False,
                        allow_leaks=False,
                        yes=False,
                        retype=False,
                        json=False,
                        agent=False,
                        format=None,
                    )
                    barrier.wait(timeout=5.0)
                    return adopt.run_adopt(ns)

                with (
                    mock.patch.object(
                        artifact_core,
                        "_draw_id10_candidate",
                        side_effect=_draw_for_thread,
                    ),
                    mock.patch.object(
                        artifact_meta, "create", side_effect=_delayed_create
                    ),
                ):
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        f_main = pool.submit(
                            _worker, main_wt, main_drop, "main-drop", "10pev-diw99"
                        )
                        f_linked = pool.submit(
                            _worker,
                            linked_wt,
                            linked_drop,
                            "linked-drop",
                            "22kam-fop77",
                        )
                        rcs = [
                            f_main.result(timeout=20.0),
                            f_linked.result(timeout=20.0),
                        ]

                self.assertEqual(rcs, [0, 0])
                self.assertFalse(main_drop.exists())
                self.assertFalse(linked_drop.exists())

                minted_ids: list[str] = []
                for wt_root in (main_wt, linked_wt):
                    if dest_type == "prompts":
                        created_files = sorted(
                            (wt_root / ".aw" / "records" / "prompts" / "pending").glob(
                                "*.prompt.md"
                            )
                        )
                        self.assertEqual(len(created_files), 1, created_files)
                        parsed_p = artifact_naming.parse_clustered(
                            created_files[0].name
                        )
                        self.assertIsNotNone(parsed_p, created_files[0].name)
                        assert parsed_p is not None
                        cid = parsed_p.group("id6")
                    else:
                        created_files = sorted(
                            (wt_root / ".aw" / "records" / "research").glob("*.md")
                        )
                        self.assertEqual(len(created_files), 1, created_files)
                        parsed_r, r_err = research_contract.parse_name(
                            created_files[0].name
                        )
                        self.assertIsNone(r_err, created_files[0].name)
                        self.assertIsNotNone(parsed_r, created_files[0].name)
                        assert parsed_r is not None
                        cid = parsed_r.id6
                    self.assertTrue(artifact_core.is_valid_id10(cid), cid)
                    self.assertTrue(
                        (
                            wt_root / ".aw" / "records" / "meta" / f"{cid}.jsonl"
                        ).is_file()
                    )
                    minted_ids.append(cid)

                self.assertEqual(len(set(minted_ids)), 2, minted_ids)
                self.assertIn("43bim-tox82", minted_ids)
                self.assertTrue(
                    any(fid in minted_ids for fid in ("10pev-diw99", "22kam-fop77")),
                    minted_ids,
                )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

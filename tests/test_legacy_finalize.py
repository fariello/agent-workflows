"""Behavioral tests for finishing legacy plans (legacyfin `60vux-heg35`).

Each test builds a real temporary git repository, stamps the repo's cutovers in
`.aw/config/project.json`, and drives the real entry points (`ipd_lifecycle.finalize`,
`cli.main([...])`, `ipd_lint.lint_file`, `config.plan_predates_cutover`), asserting on exit codes,
where the plan file ends up, its recorded history, and printed output.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from agent_workflows import artifact_meta as _meta
from agent_workflows import config as CFG
from agent_workflows import ipd_lint as L
from agent_workflows import ipd_schema as S
from tests import support
from tests.record_builder import RecordBuilder

PENDING = Path(".aw/records/plans/pending")

# A plan in the format of a pre-cutover repository: no Kind/Concern/Scope/Author, none of the
# headings added since. Only Date, Status and Id, plus whatever state it recorded.
LEGACY_PLAN = (
    "# IPD: legacy thing\n\n- Date: 2026-07-01\n- Status: approved\n- Id: lg0001\n\n"
    "## Goal\n\nDo the thing.\n"
)


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, text=True
    ).stdout


class _Repo(unittest.TestCase):
    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = support.clone_template_git_repo(
            Path(self._tmp.name), with_commit=False
        )
        (self.root / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
        self._old_cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(self._cleanup_tmp)

    def _cleanup_tmp(self) -> None:
        os.chdir(self._old_cwd)
        try:
            self._tmp.cleanup()
        except OSError:
            pass

    def stamp(self, **cutovers: str) -> None:
        p = self.root / ".aw/config/project.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "metadata_schema": 2,
                    "cutovers": cutovers,
                }
            ),
            encoding="utf-8",
        )

    def _history_messages(self, id6: str) -> str:
        ctx = _meta.legacy_context(self.root)
        events = _meta.history(id6, project_context=ctx)
        return "\n".join(str(ev.get("message") or "") for ev in events)

    def _drop_scope_paths(self, id6: str) -> None:
        log_path = self.root / ".aw/records/meta" / f"{id6}.jsonl"
        rows = [
            json.loads(line)
            for line in log_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if rows and isinstance(rows[0].get("fields"), dict):
            rows[0]["fields"].pop("scope_paths", None)
        log_path.write_text(
            "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows),
            encoding="utf-8",
        )

    def write_plan(self, text: str, name: str) -> Path:
        p = self.root / PENDING / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def commit(self, msg: str) -> str:
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", msg)
        return _git(self.root, "rev-parse", "HEAD").strip()

    def run_cli(self, *argv: str):
        res = support.run_cli_inproc(list(argv), cwd=self.root, no_color=True)
        return res.returncode, res.stdout, res.stderr


class PredicateTests(_Repo):
    def test_no_cutover_or_no_date_fails_closed(self) -> None:
        self.assertFalse(
            CFG.plan_predates_cutover(self.root, "ipd_begin_receipt", "2020-01-01")
        )
        self.stamp(ipd_begin_receipt="2026-08-24")
        self.assertFalse(
            CFG.plan_predates_cutover(self.root, "ipd_begin_receipt", None)
        )
        self.assertFalse(
            CFG.plan_predates_cutover(self.root, "ipd_begin_receipt", "garbage")
        )


class LegacyFinalizeTests(_Repo):
    def setUp(self) -> None:
        super().setUp()
        self.stamp(ipd_begin_receipt="2026-12-31", ipd_plan_format="2026-12-31")
        self.plan = RecordBuilder(self.root).plan(
            id6="lg0001",
            when="2026-07-01",
            set="legacy",
            order=1,
            slug="legacy",
            title="legacy thing",
            status="approved",
            approval="approved by maintainer",
            body="## Goal\n\nDo the thing.\n",
        )
        self._drop_scope_paths("lg0001")
        self.approval = self.commit("approve legacy")

    def test_set_executed_takes_same_route(self) -> None:
        code, out, err = self.run_cli(
            "ipd", "set", "executed", "lg0001", "--actor", "t", "-m", "done"
        )
        self.assertEqual(code, 0, out + err)
        self.assertIn("NOTICE: no begin receipt", out + err)
        self.assertTrue(
            (self.root / ".aw/records/plans/executed" / self.plan.name).is_file()
        )


class PostCutoverFinalizeTests(_Repo):
    def setUp(self) -> None:
        super().setUp()
        self.stamp(ipd_begin_receipt="2020-01-01", ipd_plan_format="2020-01-01")
        text = support.ready_plan_text(plan_id="nw0001", scope_paths="src/a.py")
        text = (
            text.replace("- [ ] E-01 ", "- [x] E-01 ", 1)
            .replace(
                "  - Execution state: pending", "  - Execution state: performed", 1
            )
            .replace("- [ ] V-01 validates E-01", "- [x] V-01 validates E-01", 1)
            .replace("  - Observed evidence:\n", "  - Observed evidence: ran it.\n", 1)
            .replace("  - Result: pending", "  - Result: pass", 1)
        )
        h1_idx = text.find("# ")
        body = text[h1_idx:] if h1_idx >= 0 else text
        self.plan = RecordBuilder(self.root).plan(
            id6="nw0001",
            when="2026-08-24",
            set="demo",
            order=1,
            slug="demo",
            title="demo",
            status="approved",
            approval="approved by maintainer",
            readiness="go-pending-approval",
            scope_paths="src/a.py",
            body=body,
        )
        self.commit("approve new")

    def test_refuses_and_names_the_flag(self) -> None:
        code, out, _err = self.run_cli(
            "ipd", "finalize", "nw0001", "--actor", "t", "-m", "x"
        )
        self.assertEqual(code, 1)
        self.assertIn("--without-receipt", out)
        self.assertIn("aw ipd begin nw0001", out)
        self.assertTrue(self.plan.is_file())

    def test_empty_reason_refused(self) -> None:
        code, out, _err = self.run_cli(
            "ipd",
            "finalize",
            "nw0001",
            "--actor",
            "t",
            "-m",
            "x",
            "--without-receipt",
            " ",
        )
        self.assertEqual(code, 2)
        self.assertIn("non-empty reason", out)

    def test_reasoned_flag_finalizes_and_records_reason(self) -> None:
        # The scope check still runs from the derived baseline: do the declared work first.
        (self.root / "src").mkdir()
        (self.root / "src/a.py").write_text("x = 1\n", encoding="utf-8")
        self.commit("the work")
        code, out, err = self.run_cli(
            "ipd",
            "finalize",
            "nw0001",
            "--actor",
            "t",
            "-m",
            "x",
            "--apply",
            "--without-receipt",
            "begin skipped by hand run",
        )
        self.assertEqual(code, 0, out + err)
        self.assertIn("NOTICE: finalized WITHOUT a begin receipt", err)
        moved = self.root / ".aw/records/plans/executed" / self.plan.name
        self.assertTrue(moved.is_file())
        self.assertIn(
            "reason: begin skipped by hand run", self._history_messages("nw0001")
        )


class LegacyCommitDoesNotWarnTests(_Repo):
    def test_no_warning_for_legacy_plan(self) -> None:
        self.stamp(ipd_begin_receipt="2026-12-31")
        self.write_plan(LEGACY_PLAN, "20260701-0001-01-legacy.ipd.md")
        self.commit("approve legacy")
        _code, _out, err = self.run_cli("test", "lg0001", "--", "true")
        self.assertNotIn("no begin receipt", err)


class LegacyFormatLintTests(_Repo):
    def _lint(self, plan: Path, checkpoint: str):
        return L.lint_file(plan, checkpoint=checkpoint)

    def test_post_cutover_same_text_still_refused(self) -> None:
        self.stamp(ipd_plan_format="2026-01-01")
        plan = self.write_plan(LEGACY_PLAN, "20260701-0001-01-legacy.ipd.md")
        res = self._lint(plan, "pre-transition")
        self.assertEqual(res.disposition, S.DISPOSITION_ERROR)
        codes = {d.code for d in res.diagnostics}
        self.assertIn("IPD-M101", codes)
        self.assertIn("IPD-H202", codes)

    def test_legacy_keeps_state_and_identity_rules(self) -> None:
        self.stamp(ipd_plan_format="2026-12-31")
        no_id = LEGACY_PLAN.replace("- Id: lg0001\n", "")
        plan = self.write_plan(no_id, "20260701-0001-01-noid.ipd.md")
        res = self._lint(plan, "pre-transition")
        self.assertEqual(res.disposition, S.DISPOSITION_ERROR)
        self.assertTrue(any("Id" in d.message for d in res.diagnostics))


if __name__ == "__main__":
    unittest.main()


class BulkIdBackfillTests(_Repo):
    """`aw ipd sync <plans...>` / `aw ipd sync --all`: Id-only, preview by default, never terminal."""

    def setUp(self) -> None:
        super().setUp()
        body = "# IPD: {n}\n\n- Date: 2026-07-01\n- Status: approved\n\n## Goal\n"
        self.a = self.write_plan(body.format(n="a"), "20260701-0001-01-a.ipd.md")
        self.b = self.write_plan(body.format(n="b"), "20260701-0001-01-b.ipd.md")
        self.done = self.root / ".aw/records/plans/executed/20260101-0001-01-old.ipd.md"
        self.done.parent.mkdir(parents=True)
        self.done_text = "# IPD: old\n\n- Status: executed\n\n## Goal\n"
        self.done.write_text(self.done_text, encoding="utf-8")
        self.commit("seed")

    def _ids(self, p: Path) -> list:
        return [
            ln
            for ln in p.read_text(encoding="utf-8").splitlines()
            if ln.startswith("- Id: ")
        ]

    def test_explicit_paths_and_unanchored_plan_reported(self) -> None:
        bad = self.write_plan("# IPD: c\n\nno metadata\n", "20260701-0001-01-c.ipd.md")
        code, out, _err = self.run_cli("ipd", "sync", str(self.a), str(bad), "--apply")
        self.assertEqual(code, 1)
        self.assertEqual(len(self._ids(self.a)), 1)
        self.assertEqual(self._ids(self.b), [])
        self.assertIn("cannot place Id", out)


class BareSyncRefusalTests(_Repo):
    def test_bare_sync_refuses_with_agent_record(self) -> None:
        code, out, _err = self.run_cli("ipd", "sync", "--agent")
        self.assertEqual(code, 2)
        rec = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(rec["cmd"], "ipd sync")
        self.assertEqual(rec["exit"], 2)


# --------------------------------------------------------------------------------------------------
# legacyfin `75wun-hin58`: finishing a legacy plan end to end (annotated header values, migration renames,
# index findings on other plans, bold Id anchors, the migration commit subject, the cutover hint).
# --------------------------------------------------------------------------------------------------

# The old format annotated header values in place, exactly as a pre-cutover repository wrote them.
ANNOTATED_PLAN = (
    "# IPD: annotated\n\n- Date: 2026-07-01 14:00\n"
    "- Status: approved (2026-07-02; executing)\n- Approval: approved by G\n"
    "- Risk tier: **Tier 3**\n- Id: lg0003\n\n## Goal\n\nDo it.\n"
)


class AnnotatedLegacyHeaderTests(_Repo):
    def setUp(self) -> None:
        super().setUp()
        self.stamp(ipd_begin_receipt="2026-12-31", ipd_plan_format="2026-12-31")
        self.plan = self.write_plan(ANNOTATED_PLAN, "20260701-1400-01-annotated.ipd.md")
        self.approval = self.commit("approve annotated")

    def test_annotated_draft_still_fails_the_execution_checkpoint(self) -> None:
        draft = ANNOTATED_PLAN.replace("approved (2026", "draft (2026").replace(
            "- Approval: approved by G\n", ""
        )
        plan = self.write_plan(draft, "20260701-1400-01-draft.ipd.md")
        res = L.lint_file(plan, checkpoint="pre-execution")
        self.assertEqual(res.disposition, S.DISPOSITION_ERROR)
        self.assertTrue(
            any("incompatible with checkpoint" in d.message for d in res.diagnostics)
        )

    # Retired per spec `45xew-rij49` Sections 4.1, 4.2, 4.4, and 5.2 step 2: post-cutover, a
    # record's status lives in `.aw/records/meta/<id6>.jsonl` as a strict enum rather than an
    # inline annotated `- Status:` bullet, so `derive_baseline` (`read_at`) no longer parses raw
    # bullet headers without a metadata log and `finalize`/`status_set` no longer rewrites inline
    # status bullets into `- Prior-Status:`.


class MigrationRenamesNotOutOfScopeTests(_Repo):
    """A plan approved BEFORE `.agents/` -> `.aw/`, finished after it."""

    def setUp(self) -> None:
        super().setUp()
        self.stamp(ipd_begin_receipt="2026-12-31", ipd_plan_format="2026-12-31")
        built = RecordBuilder(self.root).plan(
            id6="lg0004",
            when="2026-07-01",
            set="mig",
            order=1,
            slug="x",
            title="across migration",
            status="approved",
            approval="approved by maintainer",
            scope_paths="src/a.py",
            body="## Goal\n\nDo it.\n",
        )
        self.plan_name = built.name
        (self.root / ".agents/plans/pending").mkdir(parents=True)
        (self.root / ".agents/docs").mkdir(parents=True)
        for i in range(3):
            (self.root / f".agents/docs/d{i}.md").write_text(
                f"doc {i}\n", encoding="utf-8"
            )
        old_plan = self.root / ".agents/plans/pending" / self.plan_name
        old_plan.write_text(built.read_text(encoding="utf-8"), encoding="utf-8")
        built.unlink()
        built.parent.rmdir()
        built_log = self.root / ".aw/records/meta/lg0004.jsonl"
        old_log = self.root / ".agents/meta/lg0004.jsonl"
        old_log.parent.mkdir(parents=True)
        old_log.write_text(built_log.read_text(encoding="utf-8"), encoding="utf-8")
        built_log.unlink()
        built_log.parent.rmdir()
        self.commit("approve before migration")
        (self.root / ".aw/records/plans").mkdir(parents=True, exist_ok=True)
        (self.root / ".aw/docs").mkdir(parents=True)
        _git(self.root, "mv", ".agents/plans/pending", ".aw/records/plans/pending")
        _git(self.root, "mv", ".agents/meta", ".aw/records/meta")
        for i in range(3):
            _git(self.root, "mv", f".agents/docs/d{i}.md", f".aw/docs/d{i}.md")
        (self.root / "src").mkdir()
        (self.root / "src/a.py").write_text("x = 1\n", encoding="utf-8")

    def test_a_renamed_file_with_changed_content_still_needs_a_reason(self) -> None:
        (self.root / ".aw/docs/d1.md").write_text(
            "rewritten entirely\n", encoding="utf-8"
        )
        self.commit("migrate layout, do the work, and edit a moved doc")
        code, out, err = self.run_cli(
            "ipd", "finalize", "lg0004", "--actor", "t", "-m", "done", "--apply"
        )
        self.assertEqual(code, 1, out + err)
        self.assertIn(".aw/docs/d1.md", out + err)
        self.assertNotIn(".aw/docs/d0.md", out + err)


class BoldHeaderIdBackfillTests(_Repo):
    def test_bold_status_header_gets_an_id(self) -> None:
        plan = self.write_plan(
            "# IPD: bold\n\n- **Created:** 2026-07-10 14:00\n- **Status:** reviewed (x)\n\n"
            "## 0. Body\n",
            "20260710-1400-01-bold.ipd.md",
        )
        self.commit("seed bold")
        code, out, _err = self.run_cli("ipd", "sync", "--all", "--apply")
        self.assertEqual(code, 0, out)
        lines = plan.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[4][:6], "- Id: ", lines)
        self.assertEqual(lines[3], "- **Status:** reviewed (x)")


class AnnotatedApprovedPassesPreExecutionTests(_Repo):
    def test_annotated_approved_is_ready_to_execute(self) -> None:
        self.stamp(ipd_begin_receipt="2026-12-31", ipd_plan_format="2026-12-31")
        plan = self.write_plan(ANNOTATED_PLAN, "20260701-1400-01-annotated.ipd.md")
        res = L.lint_file(plan, checkpoint="pre-execution")
        self.assertEqual(res.disposition, S.DISPOSITION_CONFORMING, res.diagnostics)

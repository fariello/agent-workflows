"""Behavioral tests for finishing legacy plans (legacyfin `60vux-heg35`).

Each test builds a real temporary git repository, stamps the repo's cutovers in
`.aw/config/project.json`, and drives the real entry points (`ipd_lifecycle.finalize`,
`cli.main([...])`, `ipd_lint.lint_file`, `config.plan_predates_cutover`), asserting on exit codes,
where the plan file ends up, its recorded history, and printed output.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from agent_workflows import artifact_meta as _meta
from agent_workflows import cli
from agent_workflows import config as CFG
from agent_workflows import ipd_lifecycle as LC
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
        self.root = Path(self._tmp.name)
        _git(self.root, "init", "-q")
        _git(self.root, "config", "user.email", "t@e.com")
        _git(self.root, "config", "user.name", "T")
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
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(list(argv))
        return code, out.getvalue(), err.getvalue()


class PredicateTests(_Repo):
    def test_strictly_before_cutover_is_legacy(self) -> None:
        self.stamp(ipd_begin_receipt="2026-08-24")
        self.assertTrue(
            CFG.plan_predates_cutover(self.root, "ipd_begin_receipt", "2026-08-23")
        )
        self.assertTrue(
            CFG.plan_predates_cutover(
                self.root, "ipd_begin_receipt", "2026-08-23T23:59:00-05:00"
            )
        )
        self.assertFalse(
            CFG.plan_predates_cutover(self.root, "ipd_begin_receipt", "2026-08-24")
        )
        self.assertFalse(
            CFG.plan_predates_cutover(self.root, "ipd_begin_receipt", "20260901")
        )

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


class DeriveBaselineTests(_Repo):
    def test_finds_approval_commit_through_rename_and_edit(self) -> None:
        self.stamp()
        built = RecordBuilder(self.root).plan(
            id6="lg0001",
            when="2026-07-01",
            set="legacy",
            order=1,
            slug="x",
            title="legacy thing",
            status="draft",
            scope_paths="none",
            body="## Goal\n\nDo the thing.\n",
        )
        old = self.root / ".agents/plans/pending" / built.name
        old.parent.mkdir(parents=True)
        old.write_text(built.read_text(encoding="utf-8"), encoding="utf-8")
        built.unlink()
        built_log = self.root / ".aw/records/meta/lg0001.jsonl"
        old_log = self.root / ".agents/meta/lg0001.jsonl"
        old_log.parent.mkdir(parents=True)
        old_log.write_text(built_log.read_text(encoding="utf-8"), encoding="utf-8")
        built_log.unlink()
        self.commit("draft")
        agents_ctx = type(
            "_AgentsCtx",
            (),
            {
                "logical_roots": {
                    "records": self.root / ".agents",
                    "state": self.root / ".aw/state",
                },
                "repo_root": self.root,
                "target_repo": str(self.root),
            },
        )()
        _meta.append(
            "lg0001",
            [
                {
                    "op": "transition",
                    "from": "draft",
                    "to": "approved",
                    "message": "approve",
                },
                {
                    "op": "set",
                    "fields": {"approval": "approved by maintainer"},
                },
            ],
            actor={"tool": "test"},
            project_context=agents_ctx,
        )
        approval = self.commit("approve")
        new = self.root / PENDING / "20260701-0001-01-x.ipd.md"
        new.parent.mkdir(parents=True, exist_ok=True)
        (self.root / ".aw/records/meta").mkdir(parents=True, exist_ok=True)
        _git(self.root, "mv", str(old), str(new))
        _git(
            self.root,
            "mv",
            str(old_log),
            str(self.root / ".aw/records/meta/lg0001.jsonl"),
        )
        new.write_text(new.read_text(encoding="utf-8") + "\nmore\n", encoding="utf-8")
        self.commit("migrate and edit")
        base = LC.derive_baseline(self.root, new)
        self.assertIsNotNone(base)
        assert base is not None
        self.assertEqual(base.sha, approval)
        self.assertIsNotNone(base.state)
        assert base.state is not None
        self.assertEqual(base.state.status, "approved")

    def test_none_when_never_approved(self) -> None:
        self.stamp()
        p = RecordBuilder(self.root).plan(
            id6="lg0001",
            when="2026-07-01",
            set="legacy",
            order=1,
            slug="p",
            title="legacy thing",
            status="draft",
            scope_paths="none",
            body="## Goal\n\nDo the thing.\n",
        )
        self.commit("draft only")
        self.assertIsNone(LC.derive_baseline(self.root, p))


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

    def test_plain_finalize_moves_plan_and_records_baseline(self) -> None:
        code, out, err = self.run_cli(
            "ipd", "finalize", "lg0001", "--actor", "t", "-m", "done", "--apply"
        )
        self.assertEqual(code, 0, out + err)
        self.assertIn("NOTICE: no begin receipt", err)
        moved = self.root / ".aw/records/plans/executed" / self.plan.name
        self.assertTrue(moved.is_file())
        ctx = _meta.legacy_context(self.root)
        self.assertEqual(_meta.read("lg0001", project_context=ctx).status, "executed")
        self.assertIn(
            f"approval commit {self.approval[:12]}", self._history_messages("lg0001")
        )
        # No receipt was ever written to disk on the plan's behalf.
        self.assertFalse(
            (self.root / ".aw/state/ipd-lifecycle/lg0001.receipt.json").exists()
        )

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

    def test_scope_check_still_runs_without_receipt(self) -> None:
        code, out, _err = self.run_cli(
            "ipd",
            "finalize",
            "nw0001",
            "--actor",
            "t",
            "-m",
            "x",
            "--apply",
            "--without-receipt",
            "begin skipped",
        )
        self.assertEqual(code, 1)
        self.assertIn("--scope-ack src/a.py", out)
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

    def test_commit_warns_that_begin_was_skipped(self) -> None:
        (self.root / "src").mkdir()
        (self.root / "src/a.py").write_text("x = 1\n", encoding="utf-8")
        _code, _out, err = self.run_cli(
            "commit", "nw0001", "-m", "work", "--", "src/a.py"
        )
        self.assertIn("no begin receipt for nw0001", err)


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

    def test_pre_cutover_minimal_plan_conforms_with_advisory(self) -> None:
        self.stamp(ipd_plan_format="2026-12-31")
        plan = self.write_plan(LEGACY_PLAN, "20260701-0001-01-legacy.ipd.md")
        res = self._lint(plan, "pre-transition")
        self.assertEqual(res.disposition, S.DISPOSITION_CONFORMING, res.diagnostics)
        self.assertIn("IPD-L001", [a.code for a in res.advisories])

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

    def test_author_checkpoint_is_not_downgraded(self) -> None:
        self.stamp(ipd_plan_format="2026-12-31")
        plan = self.write_plan(LEGACY_PLAN, "20260701-0001-01-legacy.ipd.md")
        res = self._lint(plan, "author")
        self.assertEqual(res.disposition, S.DISPOSITION_ERROR)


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

    def test_all_preview_writes_nothing(self) -> None:
        code, out, _err = self.run_cli("ipd", "sync", "--all")
        self.assertEqual(code, 0, out)
        self.assertIn("would backfill Id in 2 plan(s)", out)
        self.assertEqual(self._ids(self.a), [])

    def test_all_apply_mints_unique_ids_and_skips_terminal(self) -> None:
        code, out, _err = self.run_cli("ipd", "sync", "--all", "--apply")
        self.assertEqual(code, 0, out)
        ia, ib = self._ids(self.a), self._ids(self.b)
        self.assertEqual(len(ia), 1)
        self.assertEqual(len(ib), 1)
        self.assertNotEqual(ia, ib)
        self.assertEqual(self.done.read_text(encoding="utf-8"), self.done_text)
        self.assertIn("1 terminal plan(s) skipped", out)
        # Idempotent: a second run adds nothing.
        _c, out2, _e = self.run_cli("ipd", "sync", "--all", "--apply")
        self.assertIn("backfilled Id in 0 plan(s); 2 already had one", out2)

    def test_explicit_paths_and_unanchored_plan_reported(self) -> None:
        bad = self.write_plan("# IPD: c\n\nno metadata\n", "20260701-0001-01-c.ipd.md")
        code, out, _err = self.run_cli("ipd", "sync", str(self.a), str(bad), "--apply")
        self.assertEqual(code, 1)
        self.assertEqual(len(self._ids(self.a)), 1)
        self.assertEqual(self._ids(self.b), [])
        self.assertIn("cannot place Id", out)


class MigrationSkipsTerminalPlansTests(_Repo):
    def test_executed_plan_bytes_untouched_by_migration(self) -> None:
        legacy = self.root / ".agents/plans"
        (legacy / "pending").mkdir(parents=True)
        (legacy / "executed").mkdir(parents=True)
        done_text = "# IPD: old\n\n- Status: executed\n\n## Goal\n"
        (legacy / "executed/20260101-0001-01-old.md").write_text(
            done_text, encoding="utf-8"
        )
        (legacy / "pending/20260701-0001-01-p.md").write_text(
            LEGACY_PLAN.replace("- Id: lg0001\n", ""), encoding="utf-8"
        )
        self.commit("seed legacy")
        code, out, err = self.run_cli("migrate-layout", "--yes")
        self.assertEqual(code, 0, out + err)
        moved_done = self.root / ".aw/records/plans/executed/20260101-0001-01-old.md"
        self.assertEqual(moved_done.read_text(encoding="utf-8"), done_text)
        moved_pending = self.root / ".aw/records/plans/pending/20260701-0001-01-p.md"
        self.assertIn("- Id: ", moved_pending.read_text(encoding="utf-8"))

    def test_pre_existing_pending_plan_gets_id_backfilled(self) -> None:
        pending_dir = self.root / ".aw/records/plans/pending"
        pending_dir.mkdir(parents=True)
        p = pending_dir / "20260701-0001-01-already-here.md"
        p.write_text(LEGACY_PLAN.replace("- Id: lg0001\n", ""), encoding="utf-8")
        (self.root / ".agents").mkdir(parents=True)
        (self.root / ".agents/README.md").write_text("dummy", encoding="utf-8")
        self.commit("seed existing")
        code, out, err = self.run_cli("migrate-layout", "--yes")
        self.assertEqual(code, 0, out + err)
        self.assertIn("- Id: ", p.read_text(encoding="utf-8"))

    def test_pre_existing_aw_gitignore_gains_no_index_ignores(self) -> None:
        aw_dir = self.root / ".aw"
        aw_dir.mkdir(parents=True)
        gi = aw_dir / ".gitignore"
        gi.write_text("records/*/untracked/\n", encoding="utf-8")
        (self.root / ".agents").mkdir(parents=True)
        (self.root / ".agents/README.md").write_text("dummy", encoding="utf-8")
        self.commit("seed gitignore")
        code, out, err = self.run_cli("migrate-layout", "--yes")
        self.assertEqual(code, 0, out + err)
        text = gi.read_text(encoding="utf-8")
        self.assertIn("records/*/untracked/", text)
        # No INDEX manifest exists after the cutover, so no ignore line is added (plan `37fac-dib97`).
        self.assertNotIn("INDEX.json", text)
        self.assertNotIn("INDEX.md", text)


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

    def test_reduced_lint_accepts_annotated_status_and_timed_date(self) -> None:
        res = L.lint_file(self.plan, checkpoint="pre-transition")
        self.assertEqual(res.disposition, S.DISPOSITION_CONFORMING, res.diagnostics)
        self.assertIn("IPD-L001", [a.code for a in res.advisories])

    def test_annotation_on_an_unrecognized_status_still_refuses(self) -> None:
        bad = ANNOTATED_PLAN.replace("approved (2026", "wobbly (2026")
        plan = self.write_plan(bad, "20260701-1400-01-bad.ipd.md")
        res = L.lint_file(plan, checkpoint="pre-transition")
        self.assertEqual(res.disposition, S.DISPOSITION_ERROR)
        self.assertIn("IPD-M104", {d.code for d in res.diagnostics})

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

    def test_pure_renames_need_no_scope_reason(self) -> None:
        self.commit("migrate layout and do the work")
        code, out, err = self.run_cli(
            "ipd", "finalize", "lg0004", "--actor", "t", "-m", "done", "--apply"
        )
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("--scope-reason", out + err)
        self.assertTrue(
            (self.root / ".aw/records/plans/executed" / self.plan_name).is_file()
        )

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


class IndexFindingOnAnotherPlanTests(_Repo):
    def test_other_plans_missing_id_is_a_warning_not_committed_incomplete(self) -> None:
        self.stamp(ipd_begin_receipt="2026-12-31", ipd_plan_format="2026-12-31")
        plan = RecordBuilder(self.root).plan(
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
        self.write_plan(
            "# IPD: other\n\nno metadata at all\n\n## Goal\n",
            "20260702-0001-01-other.ipd.md",
        )
        self.commit("approve, with an id-less neighbour")
        code, out, err = self.run_cli(
            "ipd", "finalize", "lg0001", "--actor", "t", "-m", "done", "--apply"
        )
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("COMMITTED-INCOMPLETE", out + err)
        # Plan `85bek-qan38` (spec `45xew-rij49` AC-26): finalize no longer scans the plans index, so the
        # neighbour's `id-missing` is neither a failure nor a finalize warning; `aw check` reports it.
        self.assertNotIn("id-missing", out + err)
        self.assertIsNone(LC.read_finalize_journal(self.root, "lg0001"))
        self.assertTrue(
            (self.root / ".aw/records/plans/executed" / plan.name).is_file()
        )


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


class NoCutoverHintTests(_Repo):
    def test_lint_and_finalize_name_the_missing_cutover(self) -> None:
        self.stamp()
        plan = RecordBuilder(self.root).plan(
            id6="lg0001",
            when="2026-07-01",
            set="legacy",
            order=1,
            slug="legacy",
            title="legacy thing",
            status="approved",
            approval="approved by maintainer",
            scope_paths="none",
            body="## Goal\n\nDo the thing.\n",
        )
        self.commit("approve with no cutovers stamped")
        res = L.lint_file(plan, checkpoint="pre-transition")
        self.assertEqual(res.disposition, S.DISPOSITION_ERROR)
        self.assertIn("IPD-L002", [a.code for a in res.advisories])
        code, out, err = self.run_cli(
            "ipd", "finalize", "lg0001", "--actor", "t", "-m", "done", "--apply"
        )
        self.assertEqual(code, 1)
        self.assertIn("no `ipd_begin_receipt` cutover", out + err)

    def test_no_hint_once_cutovers_are_stamped(self) -> None:
        self.stamp(ipd_begin_receipt="2026-01-01", ipd_plan_format="2026-01-01")
        plan = self.write_plan(LEGACY_PLAN, "20260701-0001-01-legacy.ipd.md")
        res = L.lint_file(plan, checkpoint="pre-transition")
        self.assertNotIn("IPD-L002", [a.code for a in res.advisories])


class MigrationCommitSubjectTests(_Repo):
    def test_subject_counts_only_what_the_commit_moves(self) -> None:
        (self.root / ".agents").mkdir()
        for i in range(3):
            (self.root / f".agents/n{i}.md").write_text(f"n{i}\n", encoding="utf-8")
        self.commit("seed")
        # Simulate a re-run: the moves are already committed and only a config file is new.
        (self.root / ".aw").mkdir()
        for i in range(3):
            _git(self.root, "mv", f".agents/n{i}.md", f".aw/n{i}.md")
        self.commit("first migration")
        (self.root / ".aw/config.json").write_text("{}\n", encoding="utf-8")
        paths = [f".agents/n{i}.md" for i in range(3)] + [
            f".aw/n{i}.md" for i in range(3)
        ]
        paths.append(".aw/config.json")
        msg = cli._migration_commit_message(
            self.root, paths, {"moved": 145, "ids_backfilled": 0}
        )
        self.assertNotIn("145", msg)
        self.assertIn("no files moved", msg)
        self.assertIn("1 file(s)", msg)

    def test_subject_counts_real_moves(self) -> None:
        (self.root / ".agents").mkdir()
        for i in range(2):
            (self.root / f".agents/n{i}.md").write_text(f"n{i}\n", encoding="utf-8")
        self.commit("seed")
        (self.root / ".aw").mkdir()
        for i in range(2):
            _git(self.root, "mv", f".agents/n{i}.md", f".aw/n{i}.md")
        paths = [f".agents/n{i}.md" for i in range(2)] + [
            f".aw/n{i}.md" for i in range(2)
        ]
        msg = cli._migration_commit_message(
            self.root, paths, {"moved": 2, "ids_backfilled": 0}
        )
        self.assertIn("(2 moved, 0 plan Ids backfilled, 0 other file(s))", msg)


class CitationAdvisoryNamesNoUninstalledSpecTests(_Repo):
    def test_c801_message_is_self_contained(self) -> None:
        self.stamp(ipd_plan_format="2026-01-01")
        plan = self.write_plan(
            LEGACY_PLAN.replace(
                "Do the thing.", "See agent_workflows/cli.py:120 for it."
            ),
            "20260701-0001-01-legacy.ipd.md",
        )
        res = L.lint_file(plan, checkpoint="author", citation_anchors=True)
        c801 = [a.message for a in res.advisories if a.code == "IPD-C801"]
        self.assertTrue(c801, res.advisories)
        self.assertNotIn("ipd-structure-and-linting", c801[0])


class AnnotatedApprovedPassesPreExecutionTests(_Repo):
    def test_annotated_approved_is_ready_to_execute(self) -> None:
        self.stamp(ipd_begin_receipt="2026-12-31", ipd_plan_format="2026-12-31")
        plan = self.write_plan(ANNOTATED_PLAN, "20260701-1400-01-annotated.ipd.md")
        res = L.lint_file(plan, checkpoint="pre-execution")
        self.assertEqual(res.disposition, S.DISPOSITION_CONFORMING, res.diagnostics)


class ReviewTurnLeavesStatusBehindTests(_Repo):
    """A review turn that recorded its verdict and Readiness but left Status to-review.

    Measured in runs run-20261106T033613Z-1047571 and run-20261106T170833Z-1417128: the run scored
    98juc-mec69/24kum-quv38 `reviewed`, the files still read `to-review`, and the dependent 77fus-woz20 was blocked.
    """

    def _reconcile(self, *, readiness: str | None, with_review_record: bool = True):
        from agent_workflows import review_findings as RF
        from agent_workflows import runner_shared as RS

        self.stamp()
        plan = RecordBuilder(self.root).plan(
            id6="rv0001",
            when="2026-11-01",
            set="rv",
            order=1,
            slug="r",
            title="r",
            status="to-review",
            readiness=readiness if with_review_record else None,
            body="## Goal\n\nx\n",
        )
        if with_review_record:
            RF.write_review(
                self.root
                / ".aw"
                / "records"
                / "reviews"
                / "20261101-rv-01-rv0001-r.review.md",
                subject_id="rv0001",
                subject_type="ipd",
                reviewed_at="2026-11-06",
                reviewer="m",
                verdict="APPROVE WITH REVISIONS APPLIED",
                rounds=[RF.Round(number=1, findings=(), decisions=())],
            )
        self.commit("seed")
        run_dir = self.root / ".aw/state/run"
        (run_dir / "outcomes").mkdir(parents=True)
        (run_dir / "outcomes" / "01-rv0001.json").write_text("{}", encoding="utf-8")
        item = {
            "position": 1,
            "id6": "rv0001",
            "configured_file": str(plan.relative_to(self.root)),
            "action": "review",
            "attempts": [],
        }
        disp, _ = RS.reconcile_disposition(self.root, item, run_dir, 0)
        ctx = _meta.legacy_context(self.root)
        status = _meta.read("rv0001", project_context=ctx).status
        return disp, status, self._history_messages("rv0001")

    def test_attested_readiness_promotes_status_to_reviewed(self) -> None:
        disp, status, hist = self._reconcile(
            readiness="go-pending-approval",
            with_review_record=True,
        )
        self.assertEqual(disp, "reviewed")
        self.assertEqual(status, "reviewed")
        self.assertIn("status advanced by the runner", hist)

    def test_no_readiness_leaves_status_alone(self) -> None:
        disp, status, _hist = self._reconcile(
            readiness=None,
            with_review_record=False,
        )
        self.assertEqual(disp, "fail-gate")
        self.assertEqual(status, "to-review")

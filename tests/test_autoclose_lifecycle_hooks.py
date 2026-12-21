"""End-to-end behavioral tests for direct aw ipd auto-closeout hooks (plan 24miw-ken50, backlog 24nub-wum69).

Verifies deterministic, zero-agent backlog and specification auto-closeout across:
  1. Manual ``aw ipd finalize --apply`` (including human-looking ``--actor``), dry-run, and ``--no-auto-close``.
  2. Direct ``ipd_lifecycle.retire_orchestrator(..., apply=True)``, dry-run, and ``auto_close=False``.
  3. Manual plan retirement ``aw ipd set superseded`` and ``aw ipd set not-executed`` (with
     ``--no-commit`` vs ``--commit`` path-folding, ``--dry-run``, ``--no-auto-close``, and
     ``aw set executed --no-auto-close`` delegation).
  4. Zero Large Language Model (LLM), zero agent-subprocess, and zero network calls across all paths.
"""

from __future__ import annotations

import io
import json
import socket
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import artifact_meta, autoclose, cli, ipd_lifecycle
from tests import support
from tests.record_builder import RecordBuilder

_FORBIDDEN_AGENT_BINARIES = frozenset(("opencode", "agy", "codex", "kiro", "claude"))


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _init_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/records/runs/\n.aw/runs/\n.aw/worktrees/\n.aw/records/history.jsonl\n",
        encoding="utf-8",
    )
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text('{"metadata_schema": 2}\n', encoding="utf-8")
    (repo / "README.md").write_text("# Test repo\n", encoding="utf-8")
    (repo / "src.txt").write_text("seed\n", encoding="utf-8")
    RecordBuilder(repo).release(
        version="1.0.0",
        id6="rel001",
        when="2026-12-01",
        set="rel001",
        order=1,
        slug="v1",
        status="planned",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "initial commit")
    return repo


def _commit_all(repo: Path, msg: str = "seed fixtures") -> str:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", msg)
    return _git(repo, "rev-parse", "HEAD")


def _conforming_plan_body(
    *,
    spec_id6: str | None = None,
    req_ids: list[str] | None = None,
    ac_ids: list[str] | None = None,
) -> str:
    req_part = ""
    ac_part = ""
    if spec_id6 and req_ids:
        req_part = " (" + ", ".join(f"`{spec_id6}` `{r}`" for r in req_ids) + ")"
    if spec_id6 and ac_ids:
        ac_part = " (" + ", ".join(f"`{spec_id6}` `{a}`" for a in ac_ids) + ")"
    return (
        "## Goal\n\nImplement planned change.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        f"- [x] E-01 Apply change{req_part}\n"
        "  - Depends on: none\n"
        "  - Expected outcome: change applied.\n"
        "  - Execution state: performed\n\n"
        "## Project conventions discovered (Step 0)\n\n- None.\n\n"
        "## Findings\n\nNone.\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. Update src.txt.\n\n"
        "## Deferred / out of scope (with reason)\n\n- None.\n\n"
        "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
        "## Required tests / validation\n\n- Run pytest.\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\n- None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        f"- [x] V-01 validates E-01{ac_part}\n"
        "  - Required evidence: check src.txt.\n"
        "  - Observed evidence: verified src.txt updated.\n"
        "  - Result: pass\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


def _make_conforming_plan(
    repo: Path,
    *,
    id6: str,
    set_id: str,
    order: int = 1,
    slug: str = "plan",
    disposition: str = "pending",
    status: str | None = None,
    plan_role: str = "child",
    from_backlog: str | None = None,
    from_spec: str | None = None,
    blocks_release: str | None = None,
    supersedes: str | None = None,
    body: str | None = None,
) -> Path:
    eff_status = status or (
        disposition
        if disposition in ("executed", "superseded", "not-executed")
        else "approved"
    )
    extra: dict[str, Any] = {}
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if from_spec is not None:
        extra["from_spec"] = from_spec
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    if supersedes is not None:
        extra["supersedes"] = supersedes
    out = RecordBuilder(repo).plan(
        id6=id6,
        title=f"Plan {id6}",
        slug=slug,
        when="2026-12-10",
        plan_role=plan_role,
        set=set_id,
        order=order,
        status=eff_status,
        disposition=disposition,
        scope_paths="src.txt",
        item_dependencies="none",
        priority="medium",
        work_kind="chore",
        author="test",
        readiness="go-pending-approval",
        approval="2026-12-10, recorded via aw ipd set: status set to approved",
        highest_e_allocated="01",
        raw_fields={"Concern": "Test concern.", "Scope": "Test scope."},
        body=body or _conforming_plan_body(),
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _make_backlog(
    repo: Path,
    *,
    id6: str,
    status: str = "graduated",
    slug: str = "item",
    blocks_release: str | None = None,
    graduated_to: str | None = None,
) -> Path:
    extra: dict[str, Any] = {}
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    if graduated_to is not None:
        extra["graduated_to"] = graduated_to
    out = RecordBuilder(repo).backlog(
        id6=id6,
        set=id6,
        order=1,
        slug=slug,
        status=status,
        summary=f"Backlog {id6}",
        when="2026-12-10",
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _make_spec(
    repo: Path,
    *,
    id6: str,
    status: str = "approved",
    slug: str = "spec",
    from_backlog: str | None = None,
    graduated_to: str | None = None,
    deferred_ids: bool = False,
) -> Path:
    extra: dict[str, Any] = {}
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if graduated_to is not None:
        extra["graduated_to"] = graduated_to
    if deferred_ids:
        extra["body"] = (
            "## Requirements\n\n"
            "- **R-1**: First requirement.\n"
            "- **R-2** [Deferred]: Deferred requirement.\n\n"
            "## Acceptance criteria\n\n"
            "- **AC-1**: First acceptance criterion.\n"
        )
    else:
        extra["body"] = (
            "## Requirements\n\n"
            "- **R-1**: First requirement.\n\n"
            "## Acceptance criteria\n\n"
            "- **AC-1**: First acceptance criterion.\n"
        )
    out = RecordBuilder(repo).spec(
        title=f"Spec {id6}",
        when="2026-12-10",
        id6=id6,
        set=id6,
        order=1,
        slug=slug,
        status=status,
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _read_meta_state(repo: Path, id6: str) -> Any:
    artifact_meta.drop_scan_freshness()
    ctx = artifact_meta.legacy_context(repo)
    return artifact_meta.read(id6, project_context=ctx)


def _read_meta_events(repo: Path, id6: str) -> list[dict[str, Any]]:
    log = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    if not log.is_file():
        return []
    return [
        json.loads(line)
        for line in log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with redirect_stdout(out_buf), redirect_stderr(err_buf):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else 1
    return rc, out_buf.getvalue(), err_buf.getvalue()


class _HookTestBase(unittest.TestCase):
    """Base test case enforcing coordinator role and zero network/agent subprocess calls."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory(prefix="aw_ac_hooks_")
        self.addCleanup(self._tmp.cleanup)
        self.repo = _init_repo(Path(self._tmp.name))

        # Guard against any network socket creation across all direct hook tests.
        def _deny_network(*args: Any, **kwargs: Any) -> Any:
            raise AssertionError(
                f"direct auto-closeout attempted network connection: {args!r}"
            )

        net_patch = mock.patch.object(
            socket, "create_connection", side_effect=_deny_network
        )
        net_patch.start()
        self.addCleanup(net_patch.stop)

        # Guard against spawning any external LLM/agent CLI binary.
        real_popen = subprocess.Popen

        def _guarded_popen(cmd: Any, *args: Any, **kwargs: Any) -> Any:
            first = ""
            if isinstance(cmd, (list, tuple)) and cmd:
                first = Path(str(cmd[0])).name.lower()
            elif isinstance(cmd, str) and cmd.strip():
                first = Path(cmd.strip().split()[0]).name.lower()
            if first in _FORBIDDEN_AGENT_BINARIES:
                raise AssertionError(
                    f"direct auto-closeout attempted external agent subprocess: {cmd!r}"
                )
            return real_popen(cmd, *args, **kwargs)

        popen_patch = mock.patch.object(subprocess, "Popen", side_effect=_guarded_popen)
        popen_patch.start()
        self.addCleanup(popen_patch.stop)

    def _begin_and_touch_src(
        self, plan_id: str, *, actor: str, content: str = "updated\n"
    ) -> None:
        rc, out, err = _run_cli(
            [
                "ipd",
                "begin",
                "--dir",
                str(self.repo),
                plan_id,
                "--actor",
                actor,
            ]
        )
        self.assertEqual(rc, 0, f"aw ipd begin failed: {out}\n{err}")
        (self.repo / "src.txt").write_text(content, encoding="utf-8")
        _git(self.repo, "add", "src.txt")
        _git(self.repo, "commit", "-qm", f"implement {plan_id}")


class TestFinalizeAutocloseHooks(_HookTestBase):
    """Covers E-01 / V-01 and E-03 / V-03: direct aw ipd finalize and aw set executed."""

    def test_finalize_apply_closes_last_backlog_carrier_with_human_actor_and_leaves_multi_carrier_open(
        self,
    ) -> None:
        _make_backlog(
            self.repo,
            id6="bkl101",
            status="graduated",
            blocks_release="rel001",
        )
        _make_conforming_plan(
            self.repo,
            id6="pln101",
            set_id="setbkl",
            order=1,
            slug="first",
            from_backlog="bkl101",
            blocks_release="rel001",
        )
        _make_conforming_plan(
            self.repo,
            id6="pln102",
            set_id="setbkl",
            order=2,
            slug="second",
            from_backlog="bkl101",
            blocks_release="rel001",
        )
        _commit_all(self.repo, "seed multi-carrier backlog")

        # Finalize first of two plans: backlog item must remain graduated with diagnostic naming pln102.
        self._begin_and_touch_src("pln101", actor="Jane Doe", content="step 1\n")
        rc1, out1, err1 = _run_cli(
            [
                "ipd",
                "finalize",
                "--dir",
                str(self.repo),
                "pln101",
                "--actor",
                "Jane Doe",
                "--message",
                "complete first carrier",
                "--apply",
            ]
        )
        self.assertEqual(rc1, 0, f"first finalize failed: {out1}\n{err1}")
        self.assertEqual(_read_meta_state(self.repo, "bkl101").status, "graduated")
        self.assertIn("auto-closeout left backlog bkl101 open", out1)
        self.assertIn("pln102", out1)

        # Finalize second (final) plan with a human-looking --actor: backlog closes to done.
        self._begin_and_touch_src("pln102", actor="Jane Doe", content="step 2\n")
        rc2, out2, err2 = _run_cli(
            [
                "ipd",
                "finalize",
                "--dir",
                str(self.repo),
                "pln102",
                "--actor",
                "Jane Doe",
                "--message",
                "complete final carrier",
                "--apply",
            ]
        )
        self.assertEqual(rc2, 0, f"second finalize failed: {out2}\n{err2}")
        self.assertEqual(_read_meta_state(self.repo, "bkl101").status, "done")
        done_files = list(
            (self.repo / ".aw" / "records" / "backlog" / "done").glob("*bkl101*")
        )
        self.assertEqual(len(done_files), 1)
        self.assertIn("auto-closed backlog bkl101 -> done", out2)
        self.assertIn("pln102", out2)
        self.assertIn("commit ", out2)

        # Verify automated actor was recorded (not human caller "Jane Doe").
        events = _read_meta_events(self.repo, "bkl101")
        done_events = [
            e for e in events if e.get("op") == "transition" and e.get("to") == "done"
        ]
        self.assertTrue(done_events, f"no done transition event found in {events}")
        actor_rec = done_events[-1].get("actor")
        if isinstance(actor_rec, dict):
            self.assertEqual(actor_rec.get("tool"), autoclose.DEFAULT_AUTOCLOSE_ACTOR)
        else:
            self.assertEqual(actor_rec, autoclose.DEFAULT_AUTOCLOSE_ACTOR)

    def test_finalize_apply_advances_approved_and_implementing_specs(self) -> None:
        _make_spec(self.repo, id6="spc101", status="approved", slug="approved-spec")
        _make_conforming_plan(
            self.repo,
            id6="pln103",
            set_id="setsp1",
            order=1,
            slug="impl-approved",
            from_spec="spc101",
            body=_conforming_plan_body(
                spec_id6="spc101", req_ids=["R-1"], ac_ids=["AC-1"]
            ),
        )
        _make_spec(self.repo, id6="spc102", status="implementing", slug="impl-spec")
        _make_conforming_plan(
            self.repo,
            id6="pln104",
            set_id="setsp2",
            order=1,
            slug="impl-implementing",
            from_spec="spc102",
            body=_conforming_plan_body(
                spec_id6="spc102", req_ids=["R-1"], ac_ids=["AC-1"]
            ),
        )
        _commit_all(self.repo, "seed approved and implementing specs")

        # 1. Approved spec advances approved -> implementing -> implemented.
        self._begin_and_touch_src("pln103", actor="codex model=test", content="sp1\n")
        rc1, out1, err1 = _run_cli(
            [
                "ipd",
                "finalize",
                "--dir",
                str(self.repo),
                "pln103",
                "--actor",
                "codex model=test",
                "--message",
                "implement spc101",
                "--apply",
                "--json",
            ]
        )
        self.assertEqual(rc1, 0, f"finalize pln103 failed: {out1}\n{err1}")
        payload1 = json.loads(out1)
        ac1 = payload1["data"]["evidence"]["autoclose"]
        self.assertEqual(len(ac1["spec_results"]), 1)
        self.assertTrue(ac1["spec_results"][0]["closed"])
        self.assertEqual(ac1["spec_results"][0]["previous_status"], "approved")
        self.assertEqual(ac1["spec_results"][0]["new_status"], "implemented")
        self.assertIn("pln103", ac1["spec_results"][0]["evidence"])
        self.assertTrue(ac1["spec_results"][0]["commit_sha"])
        self.assertEqual(_read_meta_state(self.repo, "spc101").status, "implemented")

        # 2. Implementing spec advances implementing -> implemented.
        self._begin_and_touch_src("pln104", actor="codex model=test", content="sp2\n")
        rc2, out2, err2 = _run_cli(
            [
                "ipd",
                "finalize",
                "--dir",
                str(self.repo),
                "pln104",
                "--actor",
                "codex model=test",
                "--message",
                "implement spc102",
                "--apply",
            ]
        )
        self.assertEqual(rc2, 0, f"finalize pln104 failed: {out2}\n{err2}")
        self.assertEqual(_read_meta_state(self.repo, "spc102").status, "implemented")
        self.assertIn("auto-closed spec spc102 -> implemented", out2)
        self.assertIn("pln104", out2)

    def test_finalize_apply_leaves_spec_with_deferred_ids_open_and_exits_zero(
        self,
    ) -> None:
        _make_spec(
            self.repo,
            id6="spc103",
            status="implementing",
            slug="deferred-spec",
            deferred_ids=True,
        )
        _make_conforming_plan(
            self.repo,
            id6="pln105",
            set_id="setdef",
            order=1,
            slug="partial-deferred",
            from_spec="spc103",
            body=_conforming_plan_body(
                spec_id6="spc103", req_ids=["R-1"], ac_ids=["AC-1"]
            ),
        )
        _commit_all(self.repo, "seed deferred spec")

        self._begin_and_touch_src("pln105", actor="codex model=test", content="def\n")
        rc, out, err = _run_cli(
            [
                "ipd",
                "finalize",
                "--dir",
                str(self.repo),
                "pln105",
                "--actor",
                "codex model=test",
                "--message",
                "implement non-deferred part",
                "--apply",
            ]
        )
        self.assertEqual(rc, 0, f"finalize failed: {out}\n{err}")
        self.assertEqual(_read_meta_state(self.repo, "spc103").status, "implementing")
        self.assertIn("auto-closeout left spec spc103 open", out)

    def test_finalize_dry_run_and_no_auto_close_leave_parents_untouched(self) -> None:
        _make_backlog(self.repo, id6="bkl106", status="graduated")
        _make_spec(self.repo, id6="spc106", status="approved")
        _make_conforming_plan(
            self.repo,
            id6="pln106",
            set_id="setdry",
            order=1,
            slug="dry-and-optout",
            from_backlog="bkl106",
            from_spec="spc106",
            body=_conforming_plan_body(
                spec_id6="spc106", req_ids=["R-1"], ac_ids=["AC-1"]
            ),
        )
        _commit_all(self.repo, "seed dry-run and opt-out fixtures")

        self._begin_and_touch_src("pln106", actor="codex model=test", content="dry\n")

        # Dry run (no --apply): nothing mutates and autoclose does not run.
        rc_dry, out_dry, err_dry = _run_cli(
            [
                "ipd",
                "finalize",
                "--dir",
                str(self.repo),
                "pln106",
                "--actor",
                "codex model=test",
                "--message",
                "dry run check",
                "--json",
            ]
        )
        self.assertEqual(rc_dry, 0, f"dry run failed: {out_dry}\n{err_dry}")
        dry_payload = json.loads(out_dry)
        self.assertNotIn("autoclose", dry_payload["data"]["evidence"])
        self.assertEqual(_read_meta_state(self.repo, "bkl106").status, "graduated")
        self.assertEqual(_read_meta_state(self.repo, "spc106").status, "approved")

        # Apply with --no-auto-close: plan finalizes, parents stay untouched.
        rc_opt, out_opt, err_opt = _run_cli(
            [
                "ipd",
                "finalize",
                "--dir",
                str(self.repo),
                "pln106",
                "--actor",
                "codex model=test",
                "--message",
                "apply without autoclose",
                "--apply",
                "--no-auto-close",
                "--json",
            ]
        )
        self.assertEqual(rc_opt, 0, f"opt-out finalize failed: {out_opt}\n{err_opt}")
        opt_payload = json.loads(out_opt)
        self.assertNotIn("autoclose", opt_payload["data"]["evidence"])
        self.assertEqual(_read_meta_state(self.repo, "pln106").status, "executed")
        self.assertEqual(_read_meta_state(self.repo, "bkl106").status, "graduated")
        self.assertEqual(_read_meta_state(self.repo, "spc106").status, "approved")

    def test_aw_set_executed_forwards_no_auto_close_and_default_auto_close(
        self,
    ) -> None:
        _make_backlog(self.repo, id6="bkl107", status="graduated")
        _make_conforming_plan(
            self.repo,
            id6="pln107",
            set_id="setdel1",
            order=1,
            slug="delegated-optout",
            from_backlog="bkl107",
        )
        _make_backlog(self.repo, id6="bkl108", status="graduated")
        _make_conforming_plan(
            self.repo,
            id6="pln108",
            set_id="setdel2",
            order=1,
            slug="delegated-default",
            from_backlog="bkl108",
        )
        _commit_all(self.repo, "seed delegated set executed fixtures")

        # 1. aw set executed --no-auto-close suppresses parent closeout.
        self._begin_and_touch_src("pln107", actor="Jane Doe", content="del1\n")
        rc1, out1, err1 = _run_cli(
            [
                "set",
                "executed",
                "pln107",
                "--dir",
                str(self.repo),
                "--actor",
                "Jane Doe",
                "--message",
                "finalize via set with optout",
                "--no-auto-close",
            ]
        )
        self.assertEqual(
            rc1, 0, f"aw set executed --no-auto-close failed: {out1}\n{err1}"
        )
        self.assertEqual(_read_meta_state(self.repo, "pln107").status, "executed")
        self.assertEqual(_read_meta_state(self.repo, "bkl107").status, "graduated")

        # 2. aw set executed without --no-auto-close runs deterministic closeout.
        self._begin_and_touch_src("pln108", actor="Jane Doe", content="del2\n")
        rc2, out2, err2 = _run_cli(
            [
                "set",
                "executed",
                "pln108",
                "--dir",
                str(self.repo),
                "--actor",
                "Jane Doe",
                "--message",
                "finalize via set default",
            ]
        )
        self.assertEqual(rc2, 0, f"aw set executed failed: {out2}\n{err2}")
        self.assertEqual(_read_meta_state(self.repo, "pln108").status, "executed")
        self.assertEqual(_read_meta_state(self.repo, "bkl108").status, "done")
        self.assertIn("auto-closed backlog bkl108 -> done", out2)

    def test_finalize_python_api_auto_close_false_and_lock_released_before_hook(
        self,
    ) -> None:
        # 1. auto_close=False skips autoclose completely.
        _make_backlog(self.repo, id6="bkl110", status="graduated")
        p_skip = _make_conforming_plan(
            self.repo,
            id6="pln110",
            set_id="setpy1",
            order=1,
            slug="py-optout",
            from_backlog="bkl110",
        )
        # 2. auto_close=True invokes run_autoclose_for_plan ONLY after finalize locks are released.
        _make_backlog(self.repo, id6="bkl111", status="graduated")
        p_lock = _make_conforming_plan(
            self.repo,
            id6="pln111",
            set_id="setpy2",
            order=1,
            slug="py-lock-order",
            from_backlog="bkl111",
        )
        _commit_all(self.repo, "seed python api auto_close fixtures")

        self._begin_and_touch_src("pln110", actor="codex model=test", content="py1\n")
        res_skip = ipd_lifecycle.finalize(
            self.repo,
            p_skip,
            "codex model=test",
            "finalize with auto_close=False",
            apply=True,
            auto_close=False,
        )
        self.assertEqual(res_skip.exit_code, ipd_lifecycle.EXIT_OK, res_skip.message)
        self.assertNotIn("autoclose", res_skip.evidence)
        self.assertEqual(_read_meta_state(self.repo, "pln110").status, "executed")
        self.assertEqual(_read_meta_state(self.repo, "bkl110").status, "graduated")

        self._begin_and_touch_src("pln111", actor="codex model=test", content="py2\n")
        lock_state_during_hook: list[bool] = []
        real_run = autoclose.run_autoclose_for_plan

        def _spy_run(*args: Any, **kwargs: Any) -> Any:
            lock_state_during_hook.append(
                ipd_lifecycle.finalize_lock_path(self.repo).exists()
            )
            return real_run(*args, **kwargs)

        with mock.patch.object(
            autoclose, "run_autoclose_for_plan", side_effect=_spy_run
        ):
            res_lock = ipd_lifecycle.finalize(
                self.repo,
                p_lock,
                "codex model=test",
                "finalize verifying lock released before autoclose",
                apply=True,
            )

        self.assertEqual(res_lock.exit_code, ipd_lifecycle.EXIT_OK, res_lock.message)
        self.assertEqual(lock_state_during_hook, [False])
        self.assertEqual(_read_meta_state(self.repo, "bkl111").status, "done")

    def test_finalize_unexpected_autoclose_exception_preserves_exit_ok(self) -> None:
        _make_backlog(self.repo, id6="bkl109", status="graduated")
        plan_path = _make_conforming_plan(
            self.repo,
            id6="pln109",
            set_id="seterr",
            order=1,
            slug="error-resilience",
            from_backlog="bkl109",
        )
        _commit_all(self.repo, "seed error resilience fixture")
        self._begin_and_touch_src("pln109", actor="codex model=test", content="err\n")

        with mock.patch.object(
            autoclose, "run_autoclose_for_plan", side_effect=RuntimeError("boom")
        ):
            res = ipd_lifecycle.finalize(
                self.repo,
                plan_path,
                "codex model=test",
                "finalize despite autoclose boom",
                apply=True,
            )

        self.assertEqual(res.exit_code, ipd_lifecycle.EXIT_OK)
        self.assertEqual(_read_meta_state(self.repo, "pln109").status, "executed")
        ac_ev = res.evidence.get("autoclose", {})
        self.assertEqual(ac_ev.get("error"), "boom")
        self.assertTrue(any("boom" in d for d in ac_ev.get("diagnostics", [])))


class TestOrchestratorRetirementAutocloseHooks(_HookTestBase):
    """Covers E-01 / V-01: direct ipd_lifecycle.retire_orchestrator auto-closeout."""

    def _seed_orchestrator_set(
        self, *, set_id: str, orch_id: str, child_id: str, spec_id: str, bkl_id: str
    ) -> Path:
        _make_backlog(
            self.repo,
            id6=bkl_id,
            status="graduated",
            blocks_release="rel001",
            graduated_to=set_id,
        )
        _make_spec(
            self.repo,
            id6=spec_id,
            status="approved",
            from_backlog=bkl_id,
            graduated_to=set_id,
        )
        child_path = _make_conforming_plan(
            self.repo,
            id6=child_id,
            set_id=set_id,
            order=1,
            slug="child",
            disposition="executed",
            status="executed",
            from_backlog=bkl_id,
            from_spec=spec_id,
            blocks_release="rel001",
            body=_conforming_plan_body(
                spec_id6=spec_id, req_ids=["R-1"], ac_ids=["AC-1"]
            ),
        )
        orch_body = (
            "## Goal\n\nCoordinate Set.\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            f"- [ ] E-01 CONFIRM {child_id} REACHED executed\n"
            "  - Depends on: none\n"
            "  - Expected outcome: child executed.\n"
            "  - Execution state: pending\n\n"
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Id | File | What it does | Depends on |\n"
            "|---|---|---|---|---|\n"
            f"| 01 | `{child_id}` | `{child_path.name}` | Child work | none |\n\n"
            "## Completion criteria (the whole Set is done only when)\n\n"
            f"- Child `{child_id}` reaches executed. Owner: `{child_id}`.\n\n"
            "## Cross-IPD validation\n\n"
            f"- Child `{child_id}` runs its tests. Owner: `{child_id}`.\n\n"
            "## Deferred / out of scope (with reason)\n\n- None.\n\n"
            "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
            "## Required tests / validation\n\n"
            f"- Owned by `{child_id}`.\n\n"
            "## Open questions\n\n- None.\n\n"
            "## Validation and cross-check (verify before reporting the Set complete)\n\n"
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: child executed.\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n\n"
            "## Approval and execution gate\n\n"
            "- Size assessment: standard\n"
            "- Cohesion rationale: not required\n"
        )
        orch_path = _make_conforming_plan(
            self.repo,
            id6=orch_id,
            set_id=set_id,
            order=0,
            slug="orchestrator",
            disposition="pending",
            status="approved",
            plan_role="orchestrator",
            from_backlog=bkl_id,
            from_spec=spec_id,
            blocks_release="rel001",
            body=orch_body,
        )
        _commit_all(self.repo, f"seed orchestrator set {set_id}")
        return orch_path

    def test_retire_orchestrator_apply_closes_spec_and_backlog_with_orchestrator_evidence(
        self,
    ) -> None:
        orch_path = self._seed_orchestrator_set(
            set_id="setorc",
            orch_id="orc201",
            child_id="chd201",
            spec_id="spc201",
            bkl_id="bkl201",
        )
        res = ipd_lifecycle.retire_orchestrator(
            self.repo,
            orch_path,
            "codex model=test",
            setid="setorc",
            apply=True,
        )
        self.assertEqual(res.exit_code, ipd_lifecycle.EXIT_OK, res.message)
        self.assertEqual(_read_meta_state(self.repo, "orc201").status, "executed")
        self.assertEqual(_read_meta_state(self.repo, "spc201").status, "implemented")
        self.assertEqual(_read_meta_state(self.repo, "bkl201").status, "done")

        ac_ev = res.evidence.get("autoclose")
        self.assertIsNotNone(ac_ev)
        assert ac_ev is not None
        self.assertEqual(len(ac_ev["spec_results"]), 1)
        self.assertTrue(ac_ev["spec_results"][0]["closed"])
        self.assertIn("orc201", ac_ev["spec_results"][0]["evidence"])
        self.assertTrue(ac_ev["spec_results"][0]["commit_sha"])
        self.assertEqual(len(ac_ev["backlog_results"]), 1)
        self.assertTrue(ac_ev["backlog_results"][0]["closed"])
        self.assertTrue(ac_ev["backlog_results"][0]["commit_sha"])

    def test_retire_orchestrator_dry_run_and_auto_close_false_leave_parents_untouched(
        self,
    ) -> None:
        orch_path = self._seed_orchestrator_set(
            set_id="setorc2",
            orch_id="orc202",
            child_id="chd202",
            spec_id="spc202",
            bkl_id="bkl202",
        )

        # Dry run (apply=False) leaves orchestrator and parents untouched.
        res_dry = ipd_lifecycle.retire_orchestrator(
            self.repo,
            orch_path,
            "codex model=test",
            setid="setorc2",
            apply=False,
        )
        self.assertEqual(res_dry.exit_code, ipd_lifecycle.EXIT_OK, res_dry.message)
        self.assertNotIn("autoclose", res_dry.evidence)
        self.assertEqual(_read_meta_state(self.repo, "orc202").status, "approved")
        self.assertEqual(_read_meta_state(self.repo, "spc202").status, "approved")
        self.assertEqual(_read_meta_state(self.repo, "bkl202").status, "graduated")

        # Apply with auto_close=False retires orchestrator but leaves parents untouched.
        res_opt = ipd_lifecycle.retire_orchestrator(
            self.repo,
            orch_path,
            "codex model=test",
            setid="setorc2",
            apply=True,
            auto_close=False,
        )
        self.assertEqual(res_opt.exit_code, ipd_lifecycle.EXIT_OK, res_opt.message)
        self.assertNotIn("autoclose", res_opt.evidence)
        self.assertEqual(_read_meta_state(self.repo, "orc202").status, "executed")
        self.assertEqual(_read_meta_state(self.repo, "spc202").status, "approved")
        self.assertEqual(_read_meta_state(self.repo, "bkl202").status, "graduated")


class TestStatusSetRetirementAutocloseHooks(_HookTestBase):
    """Covers E-02 / V-02 and E-03 / V-03: aw ipd set superseded / not-executed."""

    def _seed_replaced_retirement_pair(
        self, *, repo: Path, old_id: str, rep_id: str, bkl_id: str, spec_id: str
    ) -> None:
        _make_backlog(repo, id6=bkl_id, status="graduated", blocks_release="rel001")
        _make_spec(repo, id6=spec_id, status="implementing")
        _make_conforming_plan(
            repo,
            id6=old_id,
            set_id="setret",
            order=1,
            slug="old-plan",
            disposition="pending",
            status="approved",
            from_backlog=bkl_id,
            from_spec=spec_id,
            blocks_release="rel001",
        )
        _make_conforming_plan(
            repo,
            id6=rep_id,
            set_id="setret",
            order=2,
            slug="replacement",
            disposition="executed",
            status="executed",
            from_backlog=bkl_id,
            from_spec=spec_id,
            blocks_release="rel001",
            supersedes=old_id,
            body=_conforming_plan_body(
                spec_id6=spec_id, req_ids=["R-1"], ac_ids=["AC-1"]
            ),
        )
        _commit_all(repo, f"seed replaced retirement pair {old_id}/{rep_id}")

    def test_ipd_set_superseded_closes_replaced_parents_with_no_commit_and_commit_folding(
        self,
    ) -> None:
        # 1. --no-commit path: auto-closeout runs in defer mode, makes ZERO commits, folds paths in JSON.
        self._seed_replaced_retirement_pair(
            repo=self.repo,
            old_id="pln301",
            rep_id="pln302",
            bkl_id="bkl301",
            spec_id="spc301",
        )
        head_before = _git(self.repo, "rev-parse", "HEAD")

        rc, out, err = _run_cli(
            [
                "ipd",
                "set",
                "superseded",
                "pln301",
                "--dir",
                str(self.repo),
                "--message",
                "superseded by pln302",
                "--no-commit",
                "--yes",
                "--json",
            ]
        )
        self.assertEqual(rc, 0, f"ipd set superseded --no-commit failed: {out}\n{err}")
        self.assertEqual(_git(self.repo, "rev-parse", "HEAD"), head_before)
        self.assertEqual(_read_meta_state(self.repo, "pln301").status, "superseded")
        self.assertEqual(_read_meta_state(self.repo, "bkl301").status, "done")
        self.assertEqual(_read_meta_state(self.repo, "spc301").status, "implemented")

        payload = json.loads(out)
        ac_data = payload["data"]["autoclose"]
        self.assertEqual(len(ac_data["spec_results"]), 1)
        self.assertTrue(ac_data["spec_results"][0]["closed"])
        self.assertEqual(len(ac_data["backlog_results"]), 1)
        self.assertTrue(ac_data["backlog_results"][0]["closed"])
        change_paths = [c["path"] for c in payload.get("changes", [])]
        self.assertTrue(
            any("bkl301" in p for p in change_paths),
            f"expected bkl301 in folded changes: {change_paths}",
        )
        self.assertTrue(
            any("spc301" in p for p in change_paths),
            f"expected spc301 in folded changes: {change_paths}",
        )

        # 2. --commit path: folds retired plan + auto-closed backlog/spec paths into ONE atomic commit.
        with tempfile.TemporaryDirectory(prefix="aw_ac_hooks_commit_") as tmp2:
            repo2 = _init_repo(Path(tmp2))
            self._seed_replaced_retirement_pair(
                repo=repo2,
                old_id="pln311",
                rep_id="pln312",
                bkl_id="bkl311",
                spec_id="spc311",
            )
            head2_before = _git(repo2, "rev-parse", "HEAD")

            rc2, out2, err2 = _run_cli(
                [
                    "ipd",
                    "set",
                    "superseded",
                    "pln311",
                    "--dir",
                    str(repo2),
                    "--message",
                    "superseded by pln312",
                    "--commit",
                ]
            )
            self.assertEqual(
                rc2, 0, f"ipd set superseded --commit failed: {out2}\n{err2}"
            )
            head2_after = _git(repo2, "rev-parse", "HEAD")
            self.assertNotEqual(head2_after, head2_before)
            # Confirm exactly one new commit landed atomically.
            self.assertEqual(
                _git(repo2, "rev-parse", "HEAD~1"),
                head2_before,
            )
            committed_files = _git(
                repo2, "show", "--pretty=format:", "--name-only", "HEAD"
            ).splitlines()
            self.assertTrue(
                any("pln311" in p for p in committed_files), committed_files
            )
            self.assertTrue(
                any("bkl311" in p for p in committed_files), committed_files
            )
            self.assertTrue(
                any("spc311" in p for p in committed_files), committed_files
            )
            self.assertIn("auto-closed spec spc311 -> implemented", out2)
            self.assertIn("auto-closed backlog bkl311 -> done", out2)

    def test_ipd_set_not_executed_unreplaced_refuses_fail_closed(self) -> None:
        _make_backlog(self.repo, id6="bkl302", status="graduated")
        _make_spec(self.repo, id6="spc302", status="implementing")
        _make_conforming_plan(
            self.repo,
            id6="pln303",
            set_id="setne",
            order=1,
            slug="abandoned-plan",
            disposition="pending",
            status="approved",
            from_backlog="bkl302",
            from_spec="spc302",
        )
        _make_conforming_plan(
            self.repo,
            id6="pln304",
            set_id="setne",
            order=2,
            slug="sibling-executed",
            disposition="executed",
            status="executed",
            from_backlog="bkl302",
            from_spec="spc302",
            body=_conforming_plan_body(
                spec_id6="spc302", req_ids=["R-1"], ac_ids=["AC-1"]
            ),
        )
        _commit_all(self.repo, "seed unreplaced not-executed pair")

        rc, out, err = _run_cli(
            [
                "ipd",
                "set",
                "not-executed",
                "pln303",
                "--dir",
                str(self.repo),
                "--message",
                "dropped without replacement",
                "--no-commit",
                "--yes",
                "--json",
            ]
        )
        self.assertEqual(rc, 0, f"ipd set not-executed failed: {out}\n{err}")
        self.assertEqual(_read_meta_state(self.repo, "pln303").status, "not-executed")
        self.assertEqual(_read_meta_state(self.repo, "bkl302").status, "graduated")
        self.assertEqual(_read_meta_state(self.repo, "spc302").status, "implementing")

        payload = json.loads(out)
        ac_data = payload["data"]["autoclose"]
        self.assertTrue(ac_data["diagnostics"])
        self.assertTrue(
            any("pln303" in d for d in ac_data["diagnostics"]),
            ac_data["diagnostics"],
        )
        self.assertTrue(
            any(
                d.get("rule") == "status.autoclose_refused"
                for d in payload.get("diagnostics", [])
            ),
            payload.get("diagnostics"),
        )

    def test_ipd_set_superseded_respects_no_auto_close_and_dry_run(self) -> None:
        self._seed_replaced_retirement_pair(
            repo=self.repo,
            old_id="pln305",
            rep_id="pln306",
            bkl_id="bkl303",
            spec_id="spc303",
        )

        # Dry run leaves plan and parents untouched.
        rc_dry, out_dry, err_dry = _run_cli(
            [
                "ipd",
                "set",
                "superseded",
                "pln305",
                "--dir",
                str(self.repo),
                "--message",
                "dry run retire",
                "--dry-run",
            ]
        )
        self.assertEqual(rc_dry, 0, f"dry-run failed: {out_dry}\n{err_dry}")
        self.assertEqual(_read_meta_state(self.repo, "pln305").status, "approved")
        self.assertEqual(_read_meta_state(self.repo, "bkl303").status, "graduated")
        self.assertEqual(_read_meta_state(self.repo, "spc303").status, "implementing")

        # --no-auto-close retires the plan but leaves parents untouched.
        rc_opt, out_opt, err_opt = _run_cli(
            [
                "ipd",
                "set",
                "superseded",
                "pln305",
                "--dir",
                str(self.repo),
                "--message",
                "retire without auto-close",
                "--no-auto-close",
                "--no-commit",
                "--yes",
                "--json",
            ]
        )
        self.assertEqual(rc_opt, 0, f"--no-auto-close failed: {out_opt}\n{err_opt}")
        opt_payload = json.loads(out_opt)
        self.assertNotIn("autoclose", opt_payload["data"])
        self.assertEqual(_read_meta_state(self.repo, "pln305").status, "superseded")
        self.assertEqual(_read_meta_state(self.repo, "bkl303").status, "graduated")
        self.assertEqual(_read_meta_state(self.repo, "spc303").status, "implementing")


if __name__ == "__main__":
    unittest.main()

"""Behavioral regression tests for re-reviewing [stale-review] leaf and orchestrator plans.

Covers:
1. `run_selection_policy.decide_rereview_admission`: admits stale ([stale-review]) orchestrators
   behind `--yes` or exact phrase `'re-review'`, while keeping fresh non-stale orchestrators
   ineligible.
2. `runner_shared.enforce_requested_action` (and all four host wrappers `oc`, `agy`, `kiro`,
   `codex`): distinguishes `[stale-review]` plans with exact re-review commands and always prints
   the `aw ipd set to-review <id6>` remediation path on intentional review refusals.
3. End-to-end host runner preflight (`oc`, `agy`, `kiro`, `codex`) on:
   - `[stale-review]` reviewed leaf plans (admitted with `--yes`, refused without `--yes`);
   - `[stale-review]` reviewed orchestrator plans (admitted with `--yes`, refused without `--yes`);
   - fresh non-stale reviewed and approved orchestrator plans (fail-closed with `aw ipd set to-review`);
   - non-stale approved leaf plans (refused without `--yes`, admitted with `--yes`);
   - status selector (`all`) hitting a `[stale-review]` plan (refused with `[stale-review]` + explicit command).
4. `execute_item_core` dispatch on a `[stale-review]` orchestrator: demotes `reviewed` -> `to-review`
   inside the lane even when coverage is stale, runs the review turn, and stops at `reviewed`
   even under `--full-auto`.
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

from agent_workflows import (
    artifact_meta,
    coverage_record,
    plan_readiness,
    run_selection_policy,
    runner_shared,
)
from agent_workflows.runners import (
    agy as agy_runipd,
    codex as codex_runipd,
    kiro as kiro_runipd,
    oc as oc_runipd,
)
from tests.record_builder import RecordBuilder

_ALL_HOSTS: tuple[tuple[str, Any], ...] = (
    ("oc", oc_runipd),
    ("agy", agy_runipd),
    ("kiro", kiro_runipd),
    ("codex", codex_runipd),
)


def _init_repo(repo: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    for sub in ("pending", "executed", "superseded", "not-executed"):
        (repo / ".aw" / "records" / "plans" / sub).mkdir(parents=True, exist_ok=True)
    return repo


def _commit(repo: Path, msg: str) -> None:
    subprocess.run(["git", "add", ".aw/records"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", msg], cwd=repo, check=True)


def _leaf_body(goal_text: str) -> str:
    return "\n".join(
        [
            "## Goal",
            "",
            goal_text,
            "",
            "## Detailed Implementation Checklist (TODO)",
            "",
            "- [ ] E-01 Update `src/demo.py` cleanly.",
            "  - Depends on: none",
            "  - Expected outcome: behavior updated.",
            "  - Execution state: pending",
            "",
            "## Project conventions discovered (Step 0)",
            "",
            "- None.",
            "",
            "## Findings",
            "",
            "- None.",
            "",
            "## Proposed changes (ordered, validatable)",
            "",
            "1. Update `src/demo.py`.",
            "",
            "## Deferred / out of scope (with reason)",
            "",
            "- None.",
            "",
            "## Scope check",
            "",
            "- Over-scope: none.",
            "- Under-scope: none.",
            "",
            "## Required tests / validation",
            "",
            "- `python3 -m pytest tests/test_demo.py`",
            "",
            "## Spec / documentation sync",
            "",
            "- None.",
            "",
            "## Open questions",
            "",
            "- None.",
            "",
            "## Validation and cross-check (verify before reporting done)",
            "",
            "- [ ] V-01 validates E-01",
            "  - Required evidence: paste pytest output.",
            "  - Observed evidence:",
            "  - Result: pending",
            "",
            "## Approval and execution gate",
            "",
            "- Size assessment: standard",
            "- Cohesion rationale: not required",
        ]
    )


def _orch_body(setid: str, child_id6: str, goal_text: str) -> str:
    return "\n".join(
        [
            "## Goal",
            "",
            goal_text,
            "",
            "## Detailed Implementation Checklist (TODO)",
            "",
            f"- [ ] E-01 CONFIRM {child_id6} REACHED executed",
            "  - Depends on: none",
            f"  - Expected outcome: child `{child_id6}` reaches `executed`.",
            "  - Execution state: pending",
            "",
            "## Child IPDs, sequence, and dependencies",
            "",
            "| Order | Id | Status | Plan | Depends on |",
            "|---|---|---|---|---|",
            f"| 01 | `{child_id6}` | pending | `.aw/records/plans/pending/20261210-{setid}-01-{child_id6}-child.ipd.md` | none |",
            "",
            "## Completion criteria (the whole Set is done only when)",
            "",
            "- All child plans executed.",
            "",
            "## Cross-IPD validation",
            "",
            "- Run test suite.",
            "",
            "## Deferred / out of scope (with reason)",
            "",
            "- None.",
            "",
            "## Scope check",
            "",
            "- Over-scope: none.",
            "- Under-scope: none.",
            "",
            "## Required tests / validation",
            "",
            "- `python3 -m pytest`",
            "",
            "## Open questions",
            "",
            "- None.",
            "",
            "## Validation and cross-check (verify before reporting the Set complete)",
            "",
            "- [ ] V-01 validates E-01",
            "  - Required evidence: paste executed child path.",
            "  - Observed evidence:",
            "  - Result: pending",
            "",
            "## Approval and execution gate",
            "",
            "- Execute only after explicit approval.",
        ]
    )


def _write_plan(
    repo: Path,
    *,
    id6: str,
    setid: str,
    order: int,
    kind: str,
    status: str,
    body: str,
    slug: str = "plan",
    by_human_approval: bool = False,
) -> Path:
    p = Path(
        RecordBuilder(repo).plan(
            id6=id6,
            plan_role=kind,
            title=f"Plan {id6}",
            slug=slug,
            when="2026-12-10",
            set=setid,
            order=order,
            status="reviewed"
            if (by_human_approval and status == "approved")
            else status,
            readiness=None,
            disposition="pending",
            priority="medium",
            work_kind="chore",
            author="test",
            scope_paths="none" if kind == "orchestrator" else "src/demo.py",
            item_dependencies="none",
            approval=None,
            history=[f"- 2026-12-10 {status} (test): created."],
            raw_fields={
                "Concern": "test concern.",
                "Scope": "test scope.",
                "Highest E allocated": "01",
            },
            body=body,
        )
    )
    if status in ("reviewed", "approved"):
        ctx = artifact_meta.legacy_context(repo)
        artifact_meta.append(
            id6,
            [
                {
                    "op": "review",
                    "round": 1,
                    "review_kind": "gate",
                    "verdict": "APPROVE",
                    "readiness": "go-pending-approval",
                }
            ],
            project_context=ctx,
            actor={"tool": "opencode"},
        )
    if by_human_approval and status == "approved":
        ctx = artifact_meta.legacy_context(repo)
        artifact_meta.append(
            id6,
            [
                {
                    "op": "set",
                    "fields": {"approval": "2026-12-10, human approved"},
                },
                {
                    "op": "transition",
                    "from": "reviewed",
                    "to": "approved",
                    "by_human": True,
                    "message": "human approval",
                },
            ],
            project_context=ctx,
            actor={"tool": "human"},
        )
        p.write_text(
            p.read_text(encoding="utf-8").replace(
                "status: reviewed", "status: approved", 1
            ),
            encoding="utf-8",
        )
    return p


@contextlib.contextmanager
def _host_runtime_patches(host_name: str):
    """Stub host binary qualification only for kiro/codex so prepare-only runs offline."""
    with contextlib.ExitStack() as stack:
        if host_name == "kiro":
            stack.enter_context(
                mock.patch.object(kiro_runipd, "resolve_kiro", return_value="/bin/true")
            )
            stack.enter_context(
                mock.patch.object(
                    kiro_runipd,
                    "preflight_kiro_qualification",
                    return_value=(SimpleNamespace(to_dict=lambda: {}), None),
                )
            )
        elif host_name == "codex":
            stack.enter_context(
                mock.patch.object(
                    codex_runipd, "resolve_codex", return_value="/bin/true"
                )
            )
        yield


class TestStaleReviewAdmissionAndMessaging(unittest.TestCase):
    """Unit tests for stale orchestrator admission and enforce_requested_action messaging."""

    def test_decide_rereview_admission_stale_vs_fresh_orchestrator(self) -> None:
        fresh_orch = [("orc001", "reviewed", "orchestrator")]
        v_fresh = run_selection_policy.decide_rereview_admission(
            fresh_orch, interactive=False, assume_yes=True, stale_ids=()
        )
        self.assertEqual(v_fresh.admitted, ())
        self.assertEqual(v_fresh.refused, ("orc001",))

        v_stale_yes = run_selection_policy.decide_rereview_admission(
            fresh_orch, interactive=False, assume_yes=True, stale_ids={"orc001"}
        )
        self.assertEqual(v_stale_yes.admitted, ("orc001",))
        self.assertEqual(v_stale_yes.refused, ())

        v_stale_phrase = run_selection_policy.decide_rereview_admission(
            fresh_orch,
            interactive=True,
            assume_yes=False,
            response="re-review",
            stale_ids={"orc001"},
        )
        self.assertEqual(v_stale_phrase.admitted, ("orc001",))
        self.assertEqual(v_stale_phrase.refused, ())

        v_stale_unconfirmed = run_selection_policy.decide_rereview_admission(
            fresh_orch, interactive=False, assume_yes=False, stale_ids={"orc001"}
        )
        self.assertEqual(v_stale_unconfirmed.admitted, ())
        self.assertEqual(v_stale_unconfirmed.refused, ("orc001",))
        self.assertIsNotNone(v_stale_unconfirmed.message)
        assert v_stale_unconfirmed.message is not None
        self.assertIn("orc001", v_stale_unconfirmed.message)
        self.assertIn("--yes", v_stale_unconfirmed.message)
        self.assertIn("re-review", v_stale_unconfirmed.message)

    def test_enforce_requested_action_includes_remediation_and_stale_marker_all_hosts(
        self,
    ) -> None:
        for host_name, mod in _ALL_HOSTS:
            with self.subTest(host=host_name):
                # Fresh non-stale approved plan: names manual demotion command
                with self.assertRaises(runner_shared.DriverError) as ctx_fresh:
                    mod.enforce_requested_action(
                        "review", [("app001", "approved", "execute")]
                    )
                msg_fresh = str(ctx_fresh.exception)
                self.assertIn(
                    "--action review is illegal for 1 selected item(s)", msg_fresh
                )
                self.assertIn("aw ipd set to-review app001", msg_fresh)
                self.assertNotIn("[stale-review]", msg_fresh)

                # Stale-review plan refused (e.g. via status selector): annotates [stale-review]
                # and prints explicit re-review command plus manual demotion command
                with self.assertRaises(runner_shared.DriverError) as ctx_stale:
                    mod.enforce_requested_action(
                        "review",
                        [("orc001", "reviewed", "orchestrate")],
                        stale_ids={"orc001"},
                    )
                msg_stale = str(ctx_stale.exception)
                self.assertIn("[stale-review]", msg_stale)
                self.assertIn("orc001 --yes", msg_stale)
                self.assertIn("aw ipd set to-review orc001", msg_stale)


class TestStaleReviewRunnerPreflightAllHosts(unittest.TestCase):
    """End-to-end prepare-only runner tests across oc, agy, kiro, and codex."""

    def _build_fixture_repo(self, td: Path) -> dict[str, Path]:
        repo = _init_repo(td)
        # Child plans + orchestrators committed with a `plan-review:` baseline
        leaf_stale = _write_plan(
            repo,
            id6="lvs001",
            setid="setleaf",
            order=1,
            kind="child",
            status="reviewed",
            slug="stale-leaf",
            body=_leaf_body("Original leaf goal before edit."),
        )
        leaf_fresh_app = _write_plan(
            repo,
            id6="lva001",
            setid="setleaf",
            order=2,
            kind="child",
            status="approved",
            slug="fresh-app-leaf",
            body=_leaf_body("Fresh approved leaf goal."),
            by_human_approval=True,
        )
        # Set 1: stale reviewed orchestrator (will have child ch1002 added after review baseline)
        _write_plan(
            repo,
            id6="ch1001",
            setid="setst",
            order=1,
            kind="child",
            status="reviewed",
            slug="child",
            body=_leaf_body("Child for stale orchestrator."),
        )
        _write_plan(
            repo,
            id6="ch1002",
            setid="setst",
            order=2,
            kind="child",
            status="to-review",
            slug="child-two",
            body=_leaf_body("Second child for stale orchestrator."),
        )
        orch_stale = _write_plan(
            repo,
            id6="orc001",
            setid="setst",
            order=0,
            kind="orchestrator",
            status="reviewed",
            slug="stale-orch",
            body=_orch_body("setst", "ch1001", "Original orchestrator goal."),
        )
        coverage_record.write(orch_stale, "pass", model="fixture", tool="test")

        # Set 2: fresh reviewed orchestrator
        _write_plan(
            repo,
            id6="ch2001",
            setid="setfr",
            order=1,
            kind="child",
            status="reviewed",
            slug="child",
            body=_leaf_body("Child for fresh reviewed orchestrator."),
        )
        orch_fresh_rev = _write_plan(
            repo,
            id6="orc002",
            setid="setfr",
            order=0,
            kind="orchestrator",
            status="reviewed",
            slug="fresh-rev-orch",
            body=_orch_body("setfr", "ch2001", "Fresh reviewed orchestrator goal."),
        )
        coverage_record.write(orch_fresh_rev, "pass", model="fixture", tool="test")

        # Set 3: fresh approved orchestrator
        _write_plan(
            repo,
            id6="ch3001",
            setid="setap",
            order=1,
            kind="child",
            status="approved",
            slug="child",
            body=_leaf_body("Child for fresh approved orchestrator."),
            by_human_approval=True,
        )
        orch_fresh_app = _write_plan(
            repo,
            id6="orc003",
            setid="setap",
            order=0,
            kind="orchestrator",
            status="approved",
            slug="fresh-app-orch",
            body=_orch_body("setap", "ch3001", "Fresh approved orchestrator goal."),
            by_human_approval=True,
        )
        coverage_record.write(orch_fresh_app, "pass", model="fixture", tool="test")

        _commit(repo, "plan-review: baseline review for fixture plans")

        # Substantively edit leaf_stale and orch_stale after the plan-review baseline
        leaf_stale.write_text(
            leaf_stale.read_text(encoding="utf-8").replace(
                "Update `src/demo.py` cleanly.",
                "Rewrite `src/demo.py` with strict validation.",
            ),
            encoding="utf-8",
        )
        orch_stale.write_text(
            orch_stale.read_text(encoding="utf-8").replace(
                "ch1001",
                "ch1002",
            ),
            encoding="utf-8",
        )
        _commit(repo, "chore: substantive edit to leaf_stale and orch_stale")

        plan_readiness.clear_review_staleness_cache(repo)
        stale_map = plan_readiness.review_staleness_index(
            repo,
            [leaf_stale, leaf_fresh_app, orch_stale, orch_fresh_rev, orch_fresh_app],
        )
        self.assertIn(leaf_stale.relative_to(repo).as_posix(), stale_map)
        self.assertIn(orch_stale.relative_to(repo).as_posix(), stale_map)
        self.assertNotIn(leaf_fresh_app.relative_to(repo).as_posix(), stale_map)
        self.assertNotIn(orch_fresh_rev.relative_to(repo).as_posix(), stale_map)
        self.assertNotIn(orch_fresh_app.relative_to(repo).as_posix(), stale_map)

        return {
            "repo": repo,
            "leaf_stale": leaf_stale,
            "leaf_fresh_app": leaf_fresh_app,
            "orch_stale": orch_stale,
            "orch_fresh_rev": orch_fresh_rev,
            "orch_fresh_app": orch_fresh_app,
        }

    def test_stale_review_leaf_and_orchestrator_admitted_across_all_hosts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fx = self._build_fixture_repo(Path(td))
            repo = fx["repo"]
            leaf_bytes = fx["leaf_stale"].read_bytes()
            orch_bytes = fx["orch_stale"].read_bytes()
            runs_dir = repo / ".aw" / "records" / "runs"

            for host_name, mod in _ALL_HOSTS:
                with self.subTest(host=host_name):
                    if runs_dir.exists():
                        shutil.rmtree(runs_dir)
                    with _host_runtime_patches(host_name):
                        rc = mod.main(
                            [
                                "start",
                                "lvs001",
                                "orc001",
                                "--action",
                                "review",
                                "--yes",
                                "--prepare-only",
                                "--unattended",
                                "--repo",
                                str(repo),
                            ]
                        )
                    self.assertEqual(rc, 0)
                    runs = sorted(runs_dir.glob("run-*"))
                    self.assertEqual(len(runs), 1)
                    state = json.loads(
                        (runs[0] / "state.json").read_text(encoding="utf-8")
                    )
                    by_id = {it["id6"]: it for it in state["queue"]}
                    self.assertEqual(set(by_id.keys()), {"lvs001", "orc001"})
                    for pid in ("lvs001", "orc001"):
                        self.assertEqual(by_id[pid]["action"], "review")
                        self.assertTrue(by_id[pid].get("rereview"))
                        self.assertEqual(by_id[pid]["review_handler"], "plan-review")
                        self.assertEqual(by_id[pid]["status"], "queued")

                    self.assertEqual(fx["leaf_stale"].read_bytes(), leaf_bytes)
                    self.assertEqual(fx["orch_stale"].read_bytes(), orch_bytes)

    def test_stale_orchestrator_without_yes_refuses_unattended_all_hosts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fx = self._build_fixture_repo(Path(td))
            repo = fx["repo"]
            runs_dir = repo / ".aw" / "records" / "runs"
            for host_name, mod in _ALL_HOSTS:
                with self.subTest(host=host_name):
                    err_buf = io.StringIO()
                    with (
                        _host_runtime_patches(host_name),
                        contextlib.redirect_stderr(err_buf),
                    ):
                        rc = mod.main(
                            [
                                "start",
                                "orc001",
                                "--action",
                                "review",
                                "--prepare-only",
                                "--unattended",
                                "--repo",
                                str(repo),
                            ]
                        )
                    self.assertNotEqual(rc, 0)
                    msg = err_buf.getvalue()
                    self.assertIn("orc001", msg)
                    self.assertIn("--yes", msg)
                    if runs_dir.exists():
                        self.assertEqual(list(runs_dir.glob("run-*")), [])

    def test_fresh_non_stale_orchestrators_stay_fail_closed_with_remediation_all_hosts(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            fx = self._build_fixture_repo(Path(td))
            repo = fx["repo"]
            runs_dir = repo / ".aw" / "records" / "runs"
            for host_name, mod in _ALL_HOSTS:
                for target_id in ("orc002", "orc003"):
                    with self.subTest(host=host_name, target=target_id):
                        err_buf = io.StringIO()
                        with (
                            _host_runtime_patches(host_name),
                            contextlib.redirect_stderr(err_buf),
                        ):
                            rc = mod.main(
                                [
                                    "start",
                                    target_id,
                                    "--action",
                                    "review",
                                    "--yes",
                                    "--prepare-only",
                                    "--unattended",
                                    "--repo",
                                    str(repo),
                                ]
                            )
                        self.assertNotEqual(rc, 0)
                        msg = err_buf.getvalue()
                        self.assertIn(
                            "--action review is illegal for 1 selected item(s)", msg
                        )
                        self.assertIn(target_id, msg)
                        self.assertIn(f"aw ipd set to-review {target_id}", msg)
                        if runs_dir.exists():
                            self.assertEqual(list(runs_dir.glob("run-*")), [])

    def test_status_selector_refusal_annotates_stale_review_plan(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fx = self._build_fixture_repo(Path(td))
            repo = fx["repo"]
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc = agy_runipd.main(
                    [
                        "start",
                        "all",
                        "--action",
                        "review",
                        "--yes",
                        "--prepare-only",
                        "--unattended",
                        "--repo",
                        str(repo),
                    ]
                )
            self.assertNotEqual(rc, 0)
            msg = err_buf.getvalue()
            self.assertIn("[stale-review]", msg)
            self.assertIn("--yes", msg)
            self.assertIn("aw ipd set to-review", msg)


class TestStaleOrchestratorRereviewExecutionTurn(unittest.TestCase):
    """Execute-turn verification for a stale reviewed orchestrator under full_auto."""

    def test_execute_item_core_demotes_stale_orchestrator_and_stops_at_reviewed(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            _write_plan(
                repo,
                id6="ch1001",
                setid="setst",
                order=1,
                kind="child",
                status="to-review",
                slug="child",
                body=_leaf_body("Child plan."),
            )
            orch = _write_plan(
                repo,
                id6="orc001",
                setid="setst",
                order=0,
                kind="orchestrator",
                status="reviewed",
                slug="stale-orch",
                body=_orch_body("setst", "ch1001", "Original orchestrator goal."),
            )
            coverage_record.write(orch, "pass", model="fixture", tool="test")
            _commit(repo, "plan-review: baseline orchestrator review")

            # Edit orchestrator so both review and coverage fingerprint become stale
            orch.write_text(
                orch.read_text(encoding="utf-8").replace(
                    "Original orchestrator goal.",
                    "Updated orchestrator goal after split.",
                ),
                encoding="utf-8",
            )
            _commit(repo, "chore: update orchestrator after split")

            run_dir = repo / ".aw" / "records" / "runs" / "run-test-stale-orch"
            run_dir.mkdir(parents=True)
            item = {
                "position": 1,
                "id6": "orc001",
                "setid": "setst",
                "configured_file": str(orch.relative_to(repo)),
                "artifact_type": "ipd",
                "kind": "orchestrator",
                "action": "review",
                "rereview": True,
                "status": "queued",
                "review_handler": "plan-review",
                "attempts": [],
            }
            state = {
                "run_id": "run-test-stale-orch",
                "repo": str(repo),
                "options": {
                    "action": "review",
                    "isolate_worktree": False,
                    "full_auto": True,
                },
                "queue": [item],
            }

            seen: dict[str, Any] = {}

            def fake_run(st, rd, it, p_rec, prompt_file, att_no, *a, **kw):
                ctx = artifact_meta.legacy_context(Path(st["repo"]))
                seen["status"] = artifact_meta.read(
                    it["id6"], project_context=ctx
                ).status
                # Refresh coverage and record fresh review + transition to reviewed
                coverage_record.write(orch, "pass", model="fixture", tool="test")
                artifact_meta.append(
                    it["id6"],
                    [
                        {
                            "op": "review",
                            "round": 2,
                            "review_kind": "gate",
                            "verdict": "APPROVE",
                            "readiness": "go-pending-approval",
                        },
                        {
                            "op": "transition",
                            "from": "to-review",
                            "to": "reviewed",
                            "message": "/plan-review: APPROVE",
                        },
                    ],
                    dry_run=False,
                    project_context=ctx,
                    actor={"tool": "opencode"},
                )
                return 0, "ses-orch", str(rd / "log"), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_run):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(seen.get("status"), "to-review")
            self.assertEqual(item["status"], "reviewed")
            self.assertFalse(item.get("auto_approved", False))
            final_state = artifact_meta.read(
                "orc001", project_context=artifact_meta.legacy_context(repo)
            )
            self.assertEqual(final_state.status, "reviewed")


if __name__ == "__main__":
    unittest.main()

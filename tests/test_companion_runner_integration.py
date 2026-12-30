"""End-to-end behavioral tests for companion-safe runner prompts, carrier checks,
companion record routing, and the fail-closed public-target merge guard.

Covers IPD 34fez-wij12 (Set companion-bugs, Order 03; backlog 80zeh-bub49 items 6, 7, and 8).
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    lane_containment,
    project_context,
    runner_shared,
    storage,
    worktree_lease,
)
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.support import init_repo
from tests.record_builder import RecordBuilder, assert_field


def _transition_staged_record(
    wt: Path,
    staged_path: Path,
    id6: str,
    *,
    from_status: str = "to-review",
    to_status: str = "reviewed",
    readiness: str | None = "go-pending-approval",
) -> None:
    """Apply a log-format transition to a companion-staged record inside ``wt``."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import status_set as _ss

    lane_ctx = _ss._meta_context_for_record_path(wt, staged_path)
    events: list[dict[str, Any]] = [
        {
            "op": "transition",
            "from": from_status,
            "to": to_status,
            "message": "/plan-review (test): APPROVED",
        }
    ]
    if readiness is not None:
        events.append(
            {
                "op": "review",
                "review_kind": "gate",
                "reviewer": "test",
                "round": 1,
                "verdict": "APPROVE",
                "readiness": readiness,
                "message": "APPROVED",
            }
        )
    res = _meta.append(
        id6,
        events,
        project_context=lane_ctx,
        actor={"tool": "test"},
    )
    assert res.get("committed"), res


def _make_env(tmp_root: Path) -> dict[str, str]:
    home = tmp_root / "home"
    aw_home = tmp_root / "aw_home"
    home.mkdir(parents=True, exist_ok=True)
    aw_home.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["AW_NO_REEXEC"] = "1"
    env["HOME"] = str(home)
    env["AW_HOME"] = str(aw_home)
    env["XDG_CONFIG_HOME"] = str(home / ".config")
    env["AW_CONFIG_DIR"] = str(home / ".config" / "agent-workflows")
    env["GIT_AUTHOR_NAME"] = "Test Author"
    env["GIT_AUTHOR_EMAIL"] = "test@example.com"
    env["GIT_COMMITTER_NAME"] = "Test Committer"
    env["GIT_COMMITTER_EMAIL"] = "test@example.com"
    return env


@contextlib.contextmanager
def _patched_env(env: dict[str, str]):
    keys = (
        "HOME",
        "AW_HOME",
        "XDG_CONFIG_HOME",
        "AW_CONFIG_DIR",
        "AW_NO_REEXEC",
        "GIT_AUTHOR_NAME",
        "GIT_AUTHOR_EMAIL",
        "GIT_COMMITTER_NAME",
        "GIT_COMMITTER_EMAIL",
    )
    saved = {k: os.environ.get(k) for k in keys}
    for k in keys:
        os.environ[k] = env[k]
    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        project_context._RESOLVE_CTX_CACHE.clear()
        project_context._resolve_stored_physical_classes_cached.cache_clear()


def _provision_companion_repos(
    td_path: Path,
    *,
    init_companion_git: bool = True,
    initial_companion_commit: bool = True,
    commit_project_json: bool = True,
) -> tuple[Path, Path, dict[str, str]]:
    """Provision real target + companion repositories configured as public-target-private-companion."""
    target = td_path / "target_repo"
    companion = td_path / "companion_repo"
    support.clone_template_git_repo(target, with_commit=False)
    (target / "app.py").write_text("VALUE = 1\n", encoding="utf-8")

    companion.mkdir(parents=True, exist_ok=True)
    if init_companion_git:
        support.clone_template_git_repo(companion, with_commit=False)

    env = _make_env(td_path)
    (target / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (target / ".aw" / "system").mkdir(parents=True, exist_ok=True)
    (companion / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (companion / "records" / "plans" / "executed").mkdir(parents=True, exist_ok=True)
    (companion / "records" / "reviews").mkdir(parents=True, exist_ok=True)
    (companion / "records" / "specs").mkdir(parents=True, exist_ok=True)
    (companion / "records" / "backlog" / "open").mkdir(parents=True, exist_ok=True)

    proj_data = {
        "schema_version": 2,
        "metadata_schema": 2,
        "preset": "public-target-private-companion",
        "delivery_mode": "tracked",
        "records_backend": "companion",
        "git_policies": {"records": "companion-git"},
        "cutovers": {
            "durable_carrier": "2026-01-01",
            "carrier_obligations": "2026-01-01",
        },
    }
    proj_json = target / ".aw" / "config" / "project.json"
    proj_json.write_text(json.dumps(proj_data, indent=2) + "\n", encoding="utf-8")
    local_json = target / ".aw" / "config" / "local.json"
    local_json.write_text(
        json.dumps({"companion_dir": companion.resolve().as_posix()}, indent=2) + "\n",
        encoding="utf-8",
    )
    storage.write_local_attachment_record(
        target, companion, "test-proj", ["config", "durable_state", "records"]
    )
    (target / ".aw" / ".gitignore").write_text(
        "/config/local.json\n/state/\n/records/\n", encoding="utf-8"
    )
    stage_paths = ["app.py", ".aw/.gitignore"]
    if commit_project_json:
        stage_paths.append(".aw/config/project.json")
    subprocess.run(
        ["git", "-C", str(target), "add", "-f", *stage_paths],
        env=env,
        capture_output=True,
        check=True,
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(target),
            "commit",
            "-m",
            "initial target commit with companion target config",
        ],
        env=env,
        capture_output=True,
        check=True,
    )

    if init_companion_git and initial_companion_commit:
        (companion / "records" / "README.md").write_text(
            "# Companion records\n", encoding="utf-8"
        )
        subprocess.run(
            ["git", "-C", str(companion), "add", "--", "records/README.md"],
            env=env,
            capture_output=True,
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(companion), "commit", "-m", "initial companion records"],
            env=env,
            capture_output=True,
            check=True,
        )

    return target, companion, env


def _add_lane_worktree(
    target: Path, lane_id: str, env: dict[str, str]
) -> tuple[Path, worktree_lease.WorktreeHandle]:
    base = subprocess.run(
        ["git", "-C", str(target), "rev-parse", "HEAD"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    branch = f"aw/lane/{lane_id}"
    wt = target.parent / f"wt-{lane_id}"
    subprocess.run(
        ["git", "-C", str(target), "worktree", "add", "-b", branch, str(wt), base],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    handle = worktree_lease.WorktreeHandle(
        lane_id=lane_id, path=wt, branch=branch, base_commit=base
    )
    return wt, handle


def _plan_text(
    *,
    id6: str,
    setid: str = "cmpset",
    order: int = 1,
    slug: str = "sample",
    status: str = "to-review",
    deferred_block: str = "None.",
    extra_history: str = "",
) -> str:
    if not extra_history and status in ("reviewed", "approved", "auto-approved"):
        extra_history = "- 2026-11-21 /plan-review (test): APPROVED"
    history_entries = [f"- 2026-11-21 {status} (test): seeded."]
    if extra_history:
        history_entries.extend(
            line for line in extra_history.splitlines() if line.strip()
        )
    readiness = (
        "go-pending-approval"
        if status in ("reviewed", "approved", "auto-approved")
        else None
    )
    return str(
        RecordBuilder().plan(
            title=f"Sample plan {id6}",
            when="2026-11-21",
            plan_role="child",
            scope_paths="app.py",
            status=status,
            readiness=readiness,
            short_description=f"Sample companion plan {id6}",
            work_kind="bug",
            priority="high",
            set=setid,
            order=order,
            highest_e_allocated="01",
            author="Test",
            id6=id6,
            history=history_entries,
            raw_fields={"Concern": slug, "Scope": "`app.py`"},
            body=(
                "## Goal\n\n"
                "Update `app.py` behavior safely.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "- [ ] E-01 Update `app.py`\n"
                "  - Depends on: none\n"
                "  - Expected outcome: `app.py` exports `VALUE = 2`.\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n\n"
                "- `app.py` exports `VALUE`.\n\n"
                "## Findings\n\n"
                "1. `app.py` currently exports `VALUE = 1` instead of `2`.\n\n"
                "## Proposed changes (ordered, validatable)\n\n"
                "1. Update `app.py` to export `VALUE = 2`.\n\n"
                "## Deferred / out of scope (with reason)\n\n"
                f"{deferred_block}\n\n"
                "## Scope check\n\n"
                "- Over-scope: none.\n"
                "- Under-scope: none.\n\n"
                "## Required tests / validation\n\n"
                "- `python3 -m pytest`\n\n"
                "## Spec / documentation sync\n\n"
                "- N/A.\n\n"
                "## Open questions\n\n"
                "None.\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: Pasted test output proving `VALUE == 2`.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required\n\n"
                f"Commit only modified paths through `aw commit {id6} -- <paths>` and never push."
            ),
            text_only=True,
        )
    )


def _write_sample_plan(
    repo: Path,
    *,
    id6: str,
    setid: str = "cmpset",
    order: int = 1,
    slug: str = "sample",
    status: str = "to-review",
    disposition: str = "pending",
    deferred_block: str = "None.",
    extra_history: str = "",
) -> Path:
    if not extra_history and status in ("reviewed", "approved", "auto-approved"):
        extra_history = "- 2026-11-21 /plan-review (test): APPROVED"
    history_entries = [f"- 2026-11-21 {status} (test): seeded."]
    if extra_history:
        history_entries.extend(
            line for line in extra_history.splitlines() if line.strip()
        )
    readiness = (
        "go-pending-approval"
        if status in ("reviewed", "approved", "auto-approved")
        else None
    )
    approval = "2026-11-21, human: approved" if status == "approved" else None
    return Path(
        RecordBuilder(repo).plan(
            title=f"Sample plan {id6}",
            when="2026-11-21",
            plan_role="child",
            scope_paths="app.py",
            status=status,
            disposition=disposition,
            readiness=readiness,
            approval=approval,
            short_description=f"Sample companion plan {id6}",
            work_kind="bug",
            priority="high",
            set=setid,
            order=order,
            slug=slug,
            highest_e_allocated="01",
            author="Test",
            id6=id6,
            history=history_entries,
            body=(
                "## Goal\n\n"
                "Update `app.py` behavior safely.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "- [ ] E-01 Update `app.py`\n"
                "  - Depends on: none\n"
                "  - Expected outcome: `app.py` exports `VALUE = 2`.\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n\n"
                "- `app.py` exports `VALUE`.\n\n"
                "## Findings\n\n"
                "1. `app.py` currently exports `VALUE = 1` instead of `2`.\n\n"
                "## Proposed changes (ordered, validatable)\n\n"
                "1. Update `app.py` to export `VALUE = 2`.\n\n"
                "## Deferred / out of scope (with reason)\n\n"
                f"{deferred_block}\n\n"
                "## Scope check\n\n"
                "- Over-scope: none.\n"
                "- Under-scope: none.\n\n"
                "## Required tests / validation\n\n"
                "- `python3 -m pytest`\n\n"
                "## Spec / documentation sync\n\n"
                "- N/A.\n\n"
                "## Open questions\n\n"
                "None.\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: Pasted test output proving `VALUE == 2`.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required\n\n"
                f"Commit only modified paths through `aw commit {id6} -- <paths>` and never push."
            ),
        )
    )


def _git_head(repo: Path, env: dict[str, str]) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def _passing_validation_runner(_combined_diff: str, _merged_files: Any) -> bool:
    return True


class CompanionPromptPurityTests(unittest.TestCase):
    """E-01 / V-01: R1 prompt purity, writable lane staging, R5.1a seal, and non-isolated invariance."""

    def test_stage_companion_artifact_is_writable_link_independent_and_rejects_escapes(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            wt, _handle = _add_lane_worktree(target, "stg001", env)
            records_root = companion / "records"
            plan_path = (
                records_root
                / "plans"
                / "pending"
                / "20261121-cmpset-01-stg001-sample.ipd.md"
            )
            plan_path.write_text(_plan_text(id6="stg001"), encoding="utf-8")

            with _patched_env(env):
                staged = lane_containment.stage_companion_lane_artifact(
                    wt, plan_path, records_root
                )
                self.assertEqual(
                    staged.relative_to(wt).as_posix(),
                    ".aw/records/plans/pending/20261121-cmpset-01-stg001-sample.ipd.md",
                )
                self.assertTrue(staged.is_file())
                self.assertFalse(staged.is_symlink())
                st_staged = os.stat(staged, follow_symlinks=False)
                st_src = os.stat(plan_path, follow_symlinks=False)
                self.assertTrue(bool(st_staged.st_mode & stat.S_IWUSR))
                if os.name != "nt":
                    self.assertEqual(stat.S_IMODE(st_staged.st_mode), 0o644)
                self.assertEqual(st_staged.st_nlink, 1)
                self.assertNotEqual(
                    (st_staged.st_dev, st_staged.st_ino),
                    (st_src.st_dev, st_src.st_ino),
                )
                # Writable copy allows in-place edits without mutating companion source
                staged.write_text("# edited in lane\n", encoding="utf-8")
                self.assertIn(
                    "Sample plan stg001", plan_path.read_text(encoding="utf-8")
                )

                # Escape attempts are rejected
                outside_file = td_path / "outside.md"
                outside_file.write_text("secret\n", encoding="utf-8")
                with self.assertRaises(ValueError):
                    lane_containment.stage_companion_lane_artifact(
                        wt, outside_file, records_root
                    )
                with self.assertRaises(ValueError):
                    lane_containment.stage_companion_lane_artifact(
                        wt,
                        records_root / "plans" / ".." / ".." / "outside.md",
                        records_root,
                    )
                # Symlink inside lane staging path is rejected
                wt_sym, _ = _add_lane_worktree(target, "sym001", env)
                (wt_sym / ".aw").mkdir(parents=True, exist_ok=True)
                (wt_sym / ".aw" / "records").symlink_to(records_root)
                with self.assertRaises(ValueError):
                    lane_containment.stage_companion_lane_artifact(
                        wt_sym, plan_path, records_root
                    )

    def test_companion_prompts_satisfy_r1_purity_preserve_r5_seal_and_non_isolated(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            wt, _handle = _add_lane_worktree(target, "pur001", env)
            records_root = companion / "records"
            plan_path = (
                records_root
                / "plans"
                / "pending"
                / "20261121-cmpset-01-pur001-sample.ipd.md"
            )
            plan_path.write_text(_plan_text(id6="pur001"), encoding="utf-8")
            spec_path = (
                records_root / "specs" / "20261121-sp1111-01-sp1111-sample.spec.md"
            )
            spec_path.write_text(
                RecordBuilder().spec(
                    title="sample", id6="sp1111", status="approved", text_only=True
                ),
                encoding="utf-8",
            )
            backlog_path = (
                records_root
                / "backlog"
                / "open"
                / "20261121-cmpset-01-bk2222-sample.backlog.md"
            )
            backlog_path.write_text(
                RecordBuilder().backlog(
                    id6="bk2222", status="open", summary="sample", text_only=True
                ),
                encoding="utf-8",
            )

            run_dir = td_path / "run-20261121T150000Z-9999"
            run_dir.mkdir(parents=True, exist_ok=True)
            state: dict[str, Any] = {
                "run_id": run_dir.name,
                "repo": str(target),
                "options": {"self_finalize": True},
            }
            item: dict[str, Any] = {
                "position": 1,
                "id6": "pur001",
                "setid": "cmpset",
                "artifact_type": "ipd",
                "attempts": [{"number": 1}],
            }

            with _patched_env(env):
                # Direct calls with external companion paths must stage and satisfy R1 purity
                review_prompt = runner_shared.build_review_prompt(
                    item, state, run_dir, plan_path, target, lane_root=wt
                )
                self.assertEqual(
                    lane_containment.absolute_paths_outside_lane(review_prompt, wt), []
                )
                self.assertNotIn(str(companion), review_prompt)
                self.assertIn(
                    "/aw-plan-review .aw/records/plans/pending/20261121-cmpset-01-pur001-sample.ipd.md",
                    review_prompt,
                )

                exec_prompt = runner_shared.build_prompt(
                    item,
                    state,
                    run_dir,
                    plan_path,
                    recovery=False,
                    lane_root=wt,
                    labels=runner_shared.AGY_HOST_LABELS,
                )
                self.assertEqual(
                    lane_containment.absolute_paths_outside_lane(exec_prompt, wt), []
                )
                self.assertNotIn(str(companion), exec_prompt)
                self.assertIn(
                    "Plan file at launch: .aw/records/plans/pending/20261121-cmpset-01-pur001-sample.ipd.md",
                    exec_prompt,
                )

                spec_item = {"position": 2, "id6": "sp1111", "artifact_type": "spec"}
                spec_prompt = runner_shared.build_spec_production_prompt(
                    spec_item, state, run_dir, spec_path, target, lane_root=wt
                )
                self.assertEqual(
                    lane_containment.absolute_paths_outside_lane(spec_prompt, wt), []
                )
                self.assertNotIn(str(companion), spec_prompt)
                self.assertIn(
                    ".aw/records/specs/20261121-sp1111-01-sp1111-sample.spec.md",
                    spec_prompt,
                )

                backlog_item = {
                    "position": 3,
                    "id6": "bk2222",
                    "artifact_type": "backlog",
                }
                backlog_prompt = runner_shared.build_backlog_production_prompt(
                    backlog_item, state, run_dir, backlog_path, target, lane_root=wt
                )
                self.assertEqual(
                    lane_containment.absolute_paths_outside_lane(backlog_prompt, wt), []
                )
                self.assertNotIn(str(companion), backlog_prompt)
                self.assertIn(
                    ".aw/records/backlog/open/20261121-cmpset-01-bk2222-sample.backlog.md",
                    backlog_prompt,
                )

                # R5.1a sealed audit snapshot remains 0444 and link-independent
                staged_plan = (
                    wt
                    / ".aw"
                    / "records"
                    / "plans"
                    / "pending"
                    / "20261121-cmpset-01-pur001-sample.ipd.md"
                )
                manifest = lane_containment.materialize_lane_inputs(
                    lane_root=wt,
                    plan_path=staged_plan,
                    runbook_path=None,
                    repo=wt,
                )
                self.assertTrue(
                    lane_containment.verify_lane_input_manifest(wt).conforming
                )
                self.assertTrue(lane_containment.verify_lane_input_seal(wt).sealed)
                self.assertTrue(
                    lane_containment.verify_link_independence(wt).independent
                )
                sealed_entry = manifest.entry(lane_containment.INPUT_CLASS_PLAN)
                assert sealed_entry is not None
                with self.assertRaises(PermissionError):
                    (wt / sealed_entry.path).write_text("clobber", encoding="utf-8")

                # collect_lane_submissions must NOT overwrite agent edits to staged plan
                staged_plan.write_text("# modified by agent\n", encoding="utf-8")
                lane_containment.collect_lane_submissions(
                    run_dir=run_dir,
                    item=item,
                    run_id=run_dir.name,
                    lane_root=wt,
                    plan_path=plan_path,
                )
                self.assertEqual(
                    staged_plan.read_text(encoding="utf-8"), "# modified by agent\n"
                )
                # Subsequent retry/recovery staging with overwrite=False preserves lane edits
                re_resolved = lane_containment.resolve_companion_lane_path(
                    wt, plan_path, repo=target, overwrite=False
                )
                self.assertEqual(re_resolved, staged_plan)
                self.assertEqual(
                    staged_plan.read_text(encoding="utf-8"), "# modified by agent\n"
                )

                # Non-isolated (`lane_root=None`) remains byte-identical (spec 50wuq-buw14 R1.3)
                non_iso_review = runner_shared.build_review_prompt(
                    item, state, run_dir, plan_path, target, lane_root=None
                )
                self.assertEqual(
                    non_iso_review, f"/aw-plan-review {plan_path.as_posix()}"
                )
                non_iso_paths = lane_containment.project_worker_paths(
                    item=item,
                    run_id=run_dir.name,
                    run_dir=run_dir,
                    plan_path=plan_path,
                    lane_root=None,
                )
                self.assertEqual(non_iso_paths.prompt_plan, str(plan_path))
                self.assertEqual(non_iso_paths.prompt_run_dir, str(run_dir))

    def test_execute_item_core_companion_review_dispatch_preserves_r1_and_routes_to_companion(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            with _patched_env(env):
                plan_src = _write_sample_plan(target, id6="dsp001", slug="dispatch")
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(companion),
                        "add",
                        "--",
                        f"records/plans/pending/{plan_src.name}",
                        "records/meta/dsp001.jsonl",
                    ],
                    env=env,
                    check=True,
                    capture_output=True,
                )
                subprocess.run(
                    ["git", "-C", str(companion), "commit", "-m", "seed dispatch plan"],
                    env=env,
                    check=True,
                    capture_output=True,
                )

                run_dir = td_path / "run-20261121T151000Z-7777"
                run_dir.mkdir(parents=True, exist_ok=True)
                item: dict[str, Any] = {
                    "position": 1,
                    "id6": "dsp001",
                    "setid": "cmpset",
                    "action": "review",
                    "artifact_type": "ipd",
                    "configured_file": f".aw/records/plans/pending/{plan_src.name}",
                    "status": "queued",
                    "attempts": [],
                }
                state: dict[str, Any] = {
                    "run_id": run_dir.name,
                    "repo": str(target),
                    "queue": [item],
                    "options": {
                        "isolate_worktree": True,
                        "self_finalize": True,
                        "review_mode": "single",
                    },
                }
                main_head_before = _git_head(target, env)
                comp_head_before = _git_head(companion, env)
                observed: dict[str, Any] = {}

                def _fake_spawn_executor(
                    prompt_path: Path,
                    work_dir: Path | None,
                    _tracker: Any,
                    _plan_path: Path,
                    _attempt_no: int,
                    _session_id: str | None,
                    _use_continue: bool,
                ) -> tuple[int, str | None, Path, list[str]]:
                    assert work_dir is not None
                    prompt_text = Path(prompt_path).read_text(encoding="utf-8")
                    observed["prompt_text"] = prompt_text
                    observed["work_dir"] = Path(work_dir)
                    observed["outside"] = lane_containment.absolute_paths_outside_lane(
                        prompt_text, Path(work_dir)
                    )
                    observed["sealed"] = lane_containment.verify_lane_input_seal(
                        Path(work_dir), revision=1
                    ).sealed
                    staged_p = (
                        Path(work_dir)
                        / ".aw"
                        / "records"
                        / "plans"
                        / "pending"
                        / plan_src.name
                    )
                    _transition_staged_record(Path(work_dir), staged_p, "dsp001")
                    rev_p = (
                        Path(work_dir)
                        / ".aw"
                        / "records"
                        / "reviews"
                        / "20261121-cmpset-01-dsp001-dispatch.review.md"
                    )
                    rev_p.parent.mkdir(parents=True, exist_ok=True)
                    rev_p.write_text(
                        str(
                            RecordBuilder().review(
                                subject="dsp001", verdict="APPROVE", text_only=True
                            )
                        ),
                        encoding="utf-8",
                    )
                    log_p = run_dir / "dsp001.log"
                    log_p.write_text("AW-REVIEW: DONE\n", encoding="utf-8")
                    return 0, "sess-dsp001", log_p, ["fake-host"]

                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=False,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_fake_spawn_executor,
                    spawn_verifier=_fake_spawn_executor,
                    raw_launcher=lambda *_a, **_kw: (0, None, run_dir / "raw.log", []),
                    run_suite_check=lambda _p, _l: None,
                    process_backlog_close=lambda *_a, **_kw: None,
                    driver_module=oc_runipd,
                )

                self.assertEqual(observed.get("outside"), [])
                self.assertNotIn(str(companion), observed.get("prompt_text", ""))
                self.assertTrue(observed.get("sealed"))
                self.assertTrue(item.get("review_integrated"), item)
                self.assertEqual(_git_head(target, env), main_head_before)
                self.assertNotEqual(_git_head(companion, env), comp_head_before)
                assert_field(plan_src, "status", "reviewed")
                self.assertTrue(
                    (
                        records_root
                        / "reviews"
                        / "20261121-cmpset-01-dsp001-dispatch.review.md"
                    ).is_file()
                )

    def test_companion_retry_preserves_staged_edits_and_spec_reconcile_reads_staged_copy(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            with _patched_env(env):
                plan_src = _write_sample_plan(target, id6="rty001", slug="retry")
                spec_src = Path(
                    RecordBuilder(target).spec(
                        title="sample",
                        id6="spc111",
                        set="spc111",
                        slug="sample",
                        when="2026-11-21",
                        status="to-review",
                    )
                )
                run_dir = td_path / "run-20261121T152000Z-8888"
                run_dir.mkdir(parents=True, exist_ok=True)
                item: dict[str, Any] = {
                    "position": 1,
                    "id6": "rty001",
                    "setid": "cmpset",
                    "action": "review",
                    "artifact_type": "ipd",
                    "configured_file": f".aw/records/plans/pending/{plan_src.name}",
                    "status": "queued",
                    "attempts": [],
                }
                state: dict[str, Any] = {
                    "run_id": run_dir.name,
                    "repo": str(target),
                    "queue": [item],
                    "options": {
                        "isolate_worktree": True,
                        "self_finalize": True,
                        "review_mode": "single",
                    },
                }
                seen_on_attempt: dict[int, str] = {}

                def _fake_spawn_retry(
                    _prompt_path: Path,
                    work_dir: Path | None,
                    _tracker: Any,
                    _plan_path: Path,
                    attempt_no: int,
                    _session_id: str | None,
                    _use_continue: bool,
                ) -> tuple[int, str | None, Path, list[str]]:
                    assert work_dir is not None
                    staged_p = (
                        Path(work_dir)
                        / ".aw"
                        / "records"
                        / "plans"
                        / "pending"
                        / plan_src.name
                    )
                    seen_on_attempt[attempt_no] = staged_p.read_text(encoding="utf-8")
                    log_p = run_dir / f"rty001-a{attempt_no}.log"
                    if attempt_no == 1:
                        staged_p.write_text(
                            seen_on_attempt[attempt_no]
                            + "\n<!-- partial-attempt-1: preserved -->\n",
                            encoding="utf-8",
                        )
                        log_p.write_text("partial\n", encoding="utf-8")
                        return 1, "sess-rty1", log_p, ["fake-host"]
                    _transition_staged_record(Path(work_dir), staged_p, "rty001")
                    rev_p = (
                        Path(work_dir)
                        / ".aw"
                        / "records"
                        / "reviews"
                        / "20261121-cmpset-01-rty001-retry.review.md"
                    )
                    rev_p.parent.mkdir(parents=True, exist_ok=True)
                    rev_p.write_text("# Review\n", encoding="utf-8")
                    log_p.write_text("AW-REVIEW: DONE\n", encoding="utf-8")
                    return 0, "sess-rty1", log_p, ["fake-host"]

                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=False,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_fake_spawn_retry,
                    spawn_verifier=_fake_spawn_retry,
                    raw_launcher=lambda *_a, **_kw: (0, None, run_dir / "raw.log", []),
                    run_suite_check=lambda _p, _l: None,
                    process_backlog_close=lambda *_a, **_kw: None,
                    driver_module=oc_runipd,
                )
                item["status"] = "queued"
                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=True,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_fake_spawn_retry,
                    spawn_verifier=_fake_spawn_retry,
                    raw_launcher=lambda *_a, **_kw: (0, None, run_dir / "raw.log", []),
                    run_suite_check=lambda _p, _l: None,
                    process_backlog_close=lambda *_a, **_kw: None,
                    driver_module=oc_runipd,
                )
                self.assertIn("partial-attempt-1: preserved", seen_on_attempt[2])

                # Companion spec review reconcile reads staged lane spec & staged lane review record
                from agent_workflows import review_findings

                wt_spec, _ = _add_lane_worktree(target, "spc111", env)
                staged_spec = lane_containment.stage_companion_lane_artifact(
                    wt_spec, spec_src, records_root
                )
                _transition_staged_record(
                    wt_spec, staged_spec, "spc111", readiness=None
                )
                lane_rev = (
                    wt_spec
                    / ".aw"
                    / "records"
                    / "reviews"
                    / "20261121-spc111-01-spc111-sample.review.md"
                )
                lane_rev.parent.mkdir(parents=True, exist_ok=True)
                lane_rev.write_text(
                    review_findings.render_review(
                        subject_id="spc111",
                        subject_type="spec",
                        reviewed_at="2026-11-21",
                        reviewer="test",
                        verdict="APPROVE",
                        rounds=[
                            review_findings.Round(
                                number=1,
                                findings=(),
                                decisions=(),
                            )
                        ],
                    ),
                    encoding="utf-8",
                )
                spec_rel_logical = (
                    ".aw/records/"
                    + spec_src.resolve().relative_to(records_root.resolve()).as_posix()
                )
                spec_item = {
                    "position": 2,
                    "id6": "spc111",
                    "action": "review",
                    "artifact_type": "spec",
                    "configured_file": spec_rel_logical,
                }
                disp, _ = runner_shared.reconcile_disposition(
                    target, spec_item, run_dir, exit_code=0, plan_repo=wt_spec
                )
                self.assertEqual(disp, "reviewed", spec_item)


class CompanionCarrierCheckTests(unittest.TestCase):
    """E-02 / V-02: check_review_lane_artifacts resolves companion sibling carriers and evidence."""

    def test_check_review_lane_artifacts_passes_valid_companion_carriers_and_fails_missing(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            wt, handle = _add_lane_worktree(target, "car001", env)
            records_root = companion / "records"

            # Sibling pending carrier and executed evidence live in companion
            with _patched_env(env):
                _write_sample_plan(target, id6="sib111", order=2, slug="sibling")
                _write_sample_plan(
                    target,
                    id6="exe222",
                    order=0,
                    slug="done",
                    status="executed",
                    disposition="executed",
                )

                valid_deferred = (
                    "- Deferred follow-up work.\n"
                    "  - Carrier: sib111\n"
                    "- Completed prerequisite.\n"
                    "  - Carrier: exe222\n"
                    "  - Carrier-Evidence: .aw/records/plans/executed/20261121-cmpset-00-exe222-done.ipd.md"
                )
                plan_src = _write_sample_plan(
                    target,
                    id6="car001",
                    slug="target",
                    deferred_block=valid_deferred,
                )
                staged = lane_containment.stage_companion_lane_artifact(
                    wt, plan_src, records_root
                )
                norm_p = staged.relative_to(wt).as_posix()

                # Linked worktree inherits companion context (55gam-fin80)
                ok, reason = runner_shared.check_review_lane_artifacts(
                    target, handle, [norm_p]
                )
                self.assertTrue(ok, reason)

                # Unconfigured plain directory fallback resolves against `repo`
                unconf_dir = td_path / "unconfigured_wt"
                (unconf_dir / norm_p).parent.mkdir(parents=True, exist_ok=True)
                (unconf_dir / norm_p).write_text(
                    staged.read_text(encoding="utf-8"), encoding="utf-8"
                )
                unconf_handle = worktree_lease.WorktreeHandle(
                    lane_id="unconf",
                    path=unconf_dir,
                    branch=handle.branch,
                    base_commit=handle.base_commit,
                )
                ok_fb, reason_fb = runner_shared.check_review_lane_artifacts(
                    target, unconf_handle, [norm_p]
                )
                self.assertTrue(ok_fb, reason_fb)

                # Nonexistent carrier fails at error severity
                bad_deferred = "- Missing follow-up.\n  - Carrier: zzz999"
                staged.write_text(
                    staged.read_text(encoding="utf-8").replace(
                        valid_deferred, bad_deferred, 1
                    ),
                    encoding="utf-8",
                )
                bad_ok, bad_reason = runner_shared.check_review_lane_artifacts(
                    target, handle, [norm_p]
                )
                self.assertFalse(bad_ok)
                self.assertIn("zzz999", bad_reason)
                self.assertIn("check.ipd-uncarried-obligation", bad_reason)


class CompanionRecordRoutingAndMergeGuardTests(unittest.TestCase):
    """E-03 / E-04 / V-03 / V-04: companion routing for review/execute and target merge guard."""

    def test_companion_review_integration_routes_to_initialized_companion_and_leaves_main_untouched(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(
                td_path, init_companion_git=True, initial_companion_commit=True
            )
            wt, handle = _add_lane_worktree(target, "rev001", env)
            records_root = companion / "records"

            with _patched_env(env):
                plan_src = _write_sample_plan(target, id6="rev001", slug="sample")
                untouched_src = _write_sample_plan(
                    target, id6="unt002", order=2, slug="untouched"
                )
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(companion),
                        "add",
                        "--",
                        f"records/plans/pending/{plan_src.name}",
                        f"records/plans/pending/{untouched_src.name}",
                        "records/meta/rev001.jsonl",
                        "records/meta/unt002.jsonl",
                    ],
                    env=env,
                    check=True,
                    capture_output=True,
                )
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(companion),
                        "commit",
                        "-m",
                        "seed companion plans",
                    ],
                    env=env,
                    check=True,
                    capture_output=True,
                )
                # Unrelated untracked file in companion must never be swept into the commit
                unrelated = records_root / "unrelated.md"
                unrelated.write_text("do not commit me\n", encoding="utf-8")

                main_head_before = _git_head(target, env)
                comp_head_before = _git_head(companion, env)

                staged = lane_containment.stage_companion_lane_artifact(
                    wt, plan_src, records_root
                )
                lane_containment.stage_companion_lane_artifact(
                    wt, untouched_src, records_root
                )
                # Simulate review turn updating the staged plan and creating a .review.md
                _transition_staged_record(wt, staged, "rev001")
                revised_text = staged.read_text(encoding="utf-8")
                review_file = (
                    wt
                    / ".aw"
                    / "records"
                    / "reviews"
                    / "20261121-cmpset-01-rev001-sample.review.md"
                )
                review_file.parent.mkdir(parents=True, exist_ok=True)
                review_file.write_text(
                    str(
                        RecordBuilder().review(
                            subject="rev001", verdict="APPROVE", text_only=True
                        )
                    ),
                    encoding="utf-8",
                )

                # commit_review_lane_output must not commit private records onto target branch
                c_sha, c_paths = runner_shared.commit_review_lane_output(
                    target, handle, "rev001", host_label="aw oc run"
                )
                self.assertIsNone(c_sha)
                self.assertEqual(c_paths, ())

                integrated, reason, kind = oc_runipd.integrate_review_lane_branch(
                    target, handle, "rev001"
                )
                self.assertTrue(integrated, reason)
                self.assertEqual(kind, "integrated")
                self.assertEqual(_git_head(target, env), main_head_before)

                # Companion files updated and path-scoped commit created
                self.assertEqual(plan_src.read_text(encoding="utf-8"), revised_text)
                from agent_workflows import artifact_meta as _am

                with _am.ephemeral_if_uninitialized():
                    rev_state = _am.read(
                        "rev001", project_context=_am.legacy_context(target)
                    )
                self.assertEqual(rev_state.status, "reviewed")
                comp_review = (
                    records_root
                    / "reviews"
                    / "20261121-cmpset-01-rev001-sample.review.md"
                )
                self.assertTrue(comp_review.is_file())
                self.assertNotEqual(_git_head(companion, env), comp_head_before)

                show_files = subprocess.run(
                    [
                        "git",
                        "-C",
                        str(companion),
                        "show",
                        "--name-only",
                        "--format=",
                        "HEAD",
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.splitlines()
                self.assertEqual(
                    sorted(p for p in show_files if p.strip()),
                    [
                        "records/meta/rev001.jsonl",
                        "records/plans/pending/20261121-cmpset-01-rev001-sample.ipd.md",
                        "records/reviews/20261121-cmpset-01-rev001-sample.review.md",
                    ],
                )
                commit_msg = subprocess.run(
                    ["git", "-C", str(companion), "log", "-1", "--format=%B"],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout
                self.assertIn("AW-Item: rev001", commit_msg)
                self.assertIn("AW-Runner: aw oc run", commit_msg)
                self.assertTrue(unrelated.is_file())

    def test_companion_review_handles_unborn_head_and_unversioned_companion(
        self,
    ) -> None:
        # Case 1: initialized git companion with unborn HEAD (zero commits)
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(
                td_path, init_companion_git=True, initial_companion_commit=False
            )
            self.assertFalse(storage._git_has_commits(companion))
            wt, handle = _add_lane_worktree(target, "unb001", env)
            records_root = companion / "records"
            main_head_before = _git_head(target, env)

            with _patched_env(env):
                plan_src = _write_sample_plan(target, id6="unb001", slug="sample")
                staged = lane_containment.stage_companion_lane_artifact(
                    wt, plan_src, records_root
                )
                _transition_staged_record(wt, staged, "unb001")
                rev_file = (
                    wt
                    / ".aw"
                    / "records"
                    / "reviews"
                    / "20261121-cmpset-01-unb001-sample.review.md"
                )
                rev_file.parent.mkdir(parents=True, exist_ok=True)
                rev_file.write_text("# Review\n", encoding="utf-8")

                ok, reason, kind = agy_runipd.integrate_review_lane_branch(
                    target, handle, "unb001"
                )
                self.assertTrue(ok, reason)
                self.assertEqual(kind, "integrated")
                self.assertEqual(_git_head(target, env), main_head_before)
                self.assertTrue(storage._git_has_commits(companion))
                show_files = subprocess.run(
                    [
                        "git",
                        "-C",
                        str(companion),
                        "show",
                        "--name-only",
                        "--format=",
                        "HEAD",
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.splitlines()
                self.assertEqual(
                    sorted(p for p in show_files if p.strip()),
                    [
                        "records/meta/unb001.jsonl",
                        "records/plans/pending/20261121-cmpset-01-unb001-sample.ipd.md",
                        "records/reviews/20261121-cmpset-01-unb001-sample.review.md",
                    ],
                )

        # Case 2: unversioned companion (no .git directory)
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(
                td_path, init_companion_git=False, initial_companion_commit=False
            )
            self.assertFalse((companion / ".git").exists())
            wt, handle = _add_lane_worktree(target, "unv001", env)
            records_root = companion / "records"
            main_head_before = _git_head(target, env)

            with _patched_env(env):
                plan_src = _write_sample_plan(target, id6="unv001", slug="sample")
                staged = lane_containment.stage_companion_lane_artifact(
                    wt, plan_src, records_root
                )
                _transition_staged_record(wt, staged, "unv001")
                revised = staged.read_text(encoding="utf-8")

                ok, reason, kind = oc_runipd.integrate_review_lane_branch(
                    target, handle, "unv001"
                )
                self.assertTrue(ok, reason)
                self.assertEqual(kind, "integrated")
                self.assertEqual(_git_head(target, env), main_head_before)
                self.assertEqual(plan_src.read_text(encoding="utf-8"), revised)
                assert_field(plan_src, "status", "reviewed")

    def test_companion_review_validates_before_writing_to_companion(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            wt, handle = _add_lane_worktree(target, "bad001", env)
            records_root = companion / "records"
            with _patched_env(env):
                plan_src = _write_sample_plan(target, id6="bad001", slug="sample")
                orig_text = plan_src.read_text(encoding="utf-8")
                comp_head_before = _git_head(companion, env)
                main_head_before = _git_head(target, env)

                staged = lane_containment.stage_companion_lane_artifact(
                    wt, plan_src, records_root
                )
                staged.write_text(
                    orig_text.replace(
                        "## Deferred / out of scope (with reason)\n\nNone.",
                        "## Deferred / out of scope (with reason)\n\n- Uncarried.\n  - Carrier: zzz999",
                        1,
                    ),
                    encoding="utf-8",
                )
                ok, reason, kind = oc_runipd.integrate_review_lane_branch(
                    target, handle, "bad001"
                )
                self.assertFalse(ok)
                self.assertEqual(kind, runner_shared.INTEGRATION_REFUSAL_CONFLICT)
                self.assertIn("zzz999", reason)
                # Neither companion nor target was mutated
                self.assertEqual(plan_src.read_text(encoding="utf-8"), orig_text)
                self.assertEqual(_git_head(companion, env), comp_head_before)
                self.assertEqual(_git_head(target, env), main_head_before)

    def test_companion_execute_integration_splits_code_and_records(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            wt, handle = _add_lane_worktree(target, "exe001", env)
            records_root = companion / "records"
            pending_src = (
                records_root
                / "plans"
                / "pending"
                / "20261121-cmpset-01-exe001-sample.ipd.md"
            )
            pending_src.write_text(
                _plan_text(id6="exe001", status="approved"), encoding="utf-8"
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(companion),
                    "add",
                    "--",
                    "records/plans/pending/20261121-cmpset-01-exe001-sample.ipd.md",
                ],
                env=env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "-C", str(companion), "commit", "-m", "seed approved plan"],
                env=env,
                check=True,
                capture_output=True,
            )

            with _patched_env(env):
                staged = lane_containment.stage_companion_lane_artifact(
                    wt, pending_src, records_root
                )
                # Commit code change on target lane branch
                (wt / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
                subprocess.run(
                    ["git", "-C", str(wt), "add", "--", "app.py"],
                    env=env,
                    check=True,
                    capture_output=True,
                )
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(wt),
                        "commit",
                        "-m",
                        "work(exe001): update app.py",
                    ],
                    env=env,
                    check=True,
                    capture_output=True,
                )

                # Simulate lane moving plan from pending/ to executed/ inside gitignored .aw/records
                lane_exec_path = (
                    wt
                    / ".aw"
                    / "records"
                    / "plans"
                    / "executed"
                    / "20261121-cmpset-01-exe001-sample.ipd.md"
                )
                lane_exec_path.parent.mkdir(parents=True, exist_ok=True)
                lane_exec_path.write_text(
                    _plan_text(id6="exe001", status="executed"), encoding="utf-8"
                )
                staged.unlink()

                ok, reason, kind = oc_runipd.integrate_lane_branch(
                    target, handle, "exe001", _passing_validation_runner
                )
                self.assertTrue(ok, reason)
                self.assertEqual(kind, "integrated")

                # Target main got app.py and ZERO .aw/records/** paths
                self.assertEqual(
                    (target / "app.py").read_text(encoding="utf-8"), "VALUE = 2\n"
                )
                target_tree = subprocess.run(
                    ["git", "-C", str(target), "ls-tree", "-r", "--name-only", "HEAD"],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.splitlines()
                self.assertFalse(
                    any(
                        p == ".aw/records" or p.startswith(".aw/records/")
                        for p in target_tree
                    ),
                    target_tree,
                )

                # Companion got executed plan and removed pending plan atomically
                comp_exec = (
                    records_root
                    / "plans"
                    / "executed"
                    / "20261121-cmpset-01-exe001-sample.ipd.md"
                )
                self.assertTrue(comp_exec.is_file())
                self.assertFalse(pending_src.exists())
                comp_show = subprocess.run(
                    [
                        "git",
                        "-C",
                        str(companion),
                        "show",
                        "--name-status",
                        "--format=",
                        "HEAD",
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout
                self.assertIn("20261121-cmpset-01-exe001-sample.ipd.md", comp_show)

    def test_fail_closed_merge_guard_refuses_aw_records_file_symlink_and_rename(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            main_head_before = _git_head(target, env)

            # 1. Force-committed .aw/records/** file on lane branch
            wt1, handle1 = _add_lane_worktree(target, "lek001", env)
            leak_file = wt1 / ".aw" / "records" / "plans" / "pending" / "leak.ipd.md"
            leak_file.parent.mkdir(parents=True, exist_ok=True)
            leak_file.write_text("# Private leak\n", encoding="utf-8")
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(wt1),
                    "add",
                    "-f",
                    "--",
                    ".aw/records/plans/pending/leak.ipd.md",
                ],
                env=env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "-C", str(wt1), "commit", "-m", "force add private record"],
                env=env,
                check=True,
                capture_output=True,
            )

            # 2. Force-committed symlink at literal .aw/records on lane branch
            wt2, handle2 = _add_lane_worktree(target, "lek002", env)
            (wt2 / ".aw").mkdir(parents=True, exist_ok=True)
            (wt2 / ".aw" / "records").symlink_to(companion / "records")
            subprocess.run(
                ["git", "-C", str(wt2), "add", "-f", "--", ".aw/records"],
                env=env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "-C", str(wt2), "commit", "-m", "force add records symlink"],
                env=env,
                check=True,
                capture_output=True,
            )

            # 3. Rename of tracked file into .aw/records/**
            (target / "notes.md").write_text("public note\n", encoding="utf-8")
            subprocess.run(
                ["git", "-C", str(target), "add", "--", "notes.md"],
                env=env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "-C", str(target), "commit", "-m", "add notes.md"],
                env=env,
                check=True,
                capture_output=True,
            )
            main_head_with_notes = _git_head(target, env)
            wt3, handle3 = _add_lane_worktree(target, "lek003", env)
            (wt3 / ".aw" / "records").mkdir(parents=True, exist_ok=True)
            shutil.move(
                str(wt3 / "notes.md"), str(wt3 / ".aw" / "records" / "moved.md")
            )
            subprocess.run(
                ["git", "-C", str(wt3), "add", "-f", "--", ".aw/records/moved.md"],
                env=env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "-C", str(wt3), "rm", "--", "notes.md"],
                env=env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "-C", str(wt3), "commit", "-m", "rename notes into records"],
                env=env,
                check=True,
                capture_output=True,
            )

            with _patched_env(env):
                # Refused across BOTH oc and agy wrappers and BOTH execute and review
                for call_name, res in [
                    (
                        "oc execute file",
                        oc_runipd.integrate_lane_branch(
                            target, handle1, "lek001", _passing_validation_runner
                        ),
                    ),
                    (
                        "agy execute file",
                        agy_runipd.integrate_lane_branch(
                            target, handle1, "lek001", _passing_validation_runner
                        ),
                    ),
                    (
                        "oc review file",
                        oc_runipd.integrate_review_lane_branch(
                            target, handle1, "lek001"
                        ),
                    ),
                    (
                        "agy review file",
                        agy_runipd.integrate_review_lane_branch(
                            target, handle1, "lek001"
                        ),
                    ),
                ]:
                    ok, reason, kind = res
                    self.assertFalse(ok, f"{call_name} should refuse")
                    self.assertEqual(
                        kind, runner_shared.INTEGRATION_REFUSAL_CONFLICT, call_name
                    )
                    self.assertIn(
                        ".aw/records/plans/pending/leak.ipd.md", reason, call_name
                    )

                ok_sym, reason_sym, kind_sym = oc_runipd.integrate_lane_branch(
                    target, handle2, "lek002", _passing_validation_runner
                )
                self.assertFalse(ok_sym)
                self.assertEqual(kind_sym, runner_shared.INTEGRATION_REFUSAL_CONFLICT)
                self.assertIn(".aw/records", reason_sym)

                ok_ren, reason_ren, kind_ren = agy_runipd.integrate_lane_branch(
                    target, handle3, "lek003", _passing_validation_runner
                )
                self.assertFalse(ok_ren)
                self.assertEqual(kind_ren, runner_shared.INTEGRATION_REFUSAL_CONFLICT)
                self.assertIn(".aw/records/moved.md", reason_ren)

                # Target main HEAD and index remain completely unchanged
                self.assertEqual(_git_head(target, env), main_head_with_notes)
                self.assertNotEqual(main_head_with_notes, main_head_before)
                status = subprocess.run(
                    ["git", "-C", str(target), "status", "--porcelain"],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.strip()
                self.assertEqual(status, "")

                # Direct helper still supports branch-committed record collection (E-03(a))
                r_ok, r_reason, _r_kind, r_sha, routed = (
                    runner_shared.route_companion_lane_records(
                        target,
                        handle1,
                        "lek001",
                        host_label="aw oc run",
                        action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
                        validate_review=False,
                        include_branch_records=True,
                    )
                )
                self.assertTrue(r_ok, r_reason)
                self.assertIsNotNone(r_sha)
                self.assertIn("plans/pending/leak.ipd.md", routed)
                self.assertTrue(
                    (
                        companion / "records" / "plans" / "pending" / "leak.ipd.md"
                    ).is_file()
                )

    def test_private_target_mode_still_permits_aw_records_merges(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            env = _make_env(td_path)
            repo = td_path / "private_repo"
            init_repo(repo)
            (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
            (repo / ".aw" / "config" / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "metadata_schema": 2,
                        "preset": "private-target",
                        "delivery_mode": "tracked",
                        "records_backend": "repository",
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            (repo / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "add",
                    "--",
                    "app.py",
                    ".aw/config/project.json",
                ],
                env=env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "-C", str(repo), "commit", "-m", "initial private repo"],
                env=env,
                check=True,
                capture_output=True,
            )

            wt, handle = _add_lane_worktree(repo, "prv001", env)
            _write_sample_plan(wt, id6="prv001", slug="private")
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(wt),
                    "add",
                    "--",
                    ".aw/records/plans/pending/20261121-cmpset-01-prv001-private.ipd.md",
                    ".aw/records/meta/prv001.jsonl",
                ],
                env=env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "-C", str(wt), "commit", "-m", "review(prv001): add plan"],
                env=env,
                check=True,
                capture_output=True,
            )

            with _patched_env(env):
                ok, reason, kind = oc_runipd.integrate_review_lane_branch(
                    repo, handle, "prv001"
                )
                self.assertTrue(ok, reason)
                self.assertEqual(kind, "integrated")
                self.assertTrue(
                    (
                        repo
                        / ".aw"
                        / "records"
                        / "plans"
                        / "pending"
                        / "20261121-cmpset-01-prv001-private.ipd.md"
                    ).is_file()
                )


class TestCompanionRunnerBugFixes(unittest.TestCase):
    """Behavioral tests for IPD 75yov-gej68 E-03 & E-04 companion fixes.

    Tier split (IPD 85suh-gof99): the two fast behavioral invariants carry a per-test
    ``@pytest.mark.core``; the multi-worktree subprocess integration tests stay in the thorough
    tier (``make test-all``, ``aw suite --thorough``, or an explicit-path run). No test was deleted.
    """

    def test_backlog_close_isolated_non_gated_and_non_isolated_companion(self) -> None:
        from agent_workflows import artifact_meta

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            with _patched_env(env):
                # 1. Isolated companion lane non-gated backlog close
                bkl_id = "bkl101"
                pln_id = "pln101"
                bkl_path = Path(
                    RecordBuilder(target).backlog(
                        title="Companion non-gated backlog",
                        id6=bkl_id,
                        slug="non-gated",
                        status="graduated",
                        disposition="graduated",
                        when="2026-11-24",
                    )
                )
                pln_path = Path(
                    RecordBuilder(target).plan(
                        title="Carry non-gated companion backlog",
                        id6=pln_id,
                        set="cmpset",
                        order=1,
                        slug="carry-non-gated",
                        status="approved",
                        disposition="pending",
                        from_backlog=bkl_id,
                        when="2026-11-24",
                    )
                )
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(companion),
                        "add",
                        "--",
                        bkl_path.relative_to(companion).as_posix(),
                        f"records/meta/{bkl_id}.jsonl",
                        pln_path.relative_to(companion).as_posix(),
                        f"records/meta/{pln_id}.jsonl",
                    ],
                    env=env,
                    check=True,
                    capture_output=True,
                )
                subprocess.run(
                    ["git", "-C", str(companion), "commit", "-m", "seed non-gated"],
                    env=env,
                    check=True,
                    capture_output=True,
                )

                wt, handle = _add_lane_worktree(target, pln_id, env)
                staged_pln = lane_containment.stage_companion_lane_artifact(
                    wt, pln_path, records_root
                )
                # Simulate finalize moving the staged plan to executed/ inside lane
                exec_dir = wt / ".aw" / "records" / "plans" / "executed"
                exec_dir.mkdir(parents=True, exist_ok=True)
                staged_exec = exec_dir / staged_pln.name
                staged_pln.rename(staged_exec)

                overrides = runner_shared.lane_executed_carrier_override(
                    target,
                    wt,
                    {
                        "id6": pln_id,
                        "configured_file": f".aw/records/plans/pending/{pln_path.name}",
                    },
                )
                self.assertEqual(len(overrides), 1, overrides)
                self.assertIn("plans/executed/", next(iter(overrides.values())))

                run_dir = records_root / "runs" / "run-bkl-iso"
                run_dir.mkdir(parents=True, exist_ok=True)
                item: dict[str, Any] = {
                    "position": 1,
                    "id6": pln_id,
                    "setid": "cmpset",
                    "from_backlog": bkl_id,
                    "configured_file": f".aw/records/plans/pending/{pln_path.name}",
                    "attempts": [],
                }
                state: dict[str, Any] = {
                    "run_id": run_dir.name,
                    "repo": str(target),
                    "queue": [item],
                }
                oc_runipd.process_backlog_close(
                    run_dir, state, item, lane_repo=wt, lane_handle=handle
                )
                bc = item.get("backlog_close") or {}
                self.assertTrue(bc.get("closed"), bc)
                self.assertIsNone(bc.get("commit"))
                self.assertEqual(bc.get("wrote_in"), "lane")
                self.assertTrue(
                    str(bc.get("evidence") or "").startswith(".aw/records/")
                )
                # Live companion must NOT be mutated before integration
                self.assertTrue(bkl_path.is_file())
                self.assertFalse(
                    (records_root / "backlog" / "done" / bkl_path.name).exists()
                )
                # Target lane branch must NOT contain .aw/records commits
                wt_head_diff = subprocess.run(
                    [
                        "git",
                        "-C",
                        str(wt),
                        "diff",
                        "--name-only",
                        handle.base_commit,
                        "HEAD",
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.strip()
                self.assertEqual(wt_head_diff, "")

                # Routing at integration atomically moves backlog item to done/ in companion
                ok_r, reason_r, _kind_r, sha_r, _routed = (
                    runner_shared.route_companion_lane_records(
                        target,
                        handle,
                        pln_id,
                        host_label="aw oc run",
                        run_id=run_dir.name,
                        action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
                        validate_review=False,
                    )
                )
                self.assertTrue(ok_r, reason_r)
                self.assertIsNotNone(sha_r)
                self.assertTrue(
                    (records_root / "backlog" / "done" / bkl_path.name).is_file()
                )
                self.assertFalse(bkl_path.exists())

                # 2. Non-isolated companion close commits in companion git with zero false integrity warnings
                bkl2 = "bkl102"
                pln2 = "pln102"
                bkl2_path = Path(
                    RecordBuilder(target).backlog(
                        title="Companion non-isolated backlog",
                        id6=bkl2,
                        slug="non-isolated",
                        status="graduated",
                        disposition="graduated",
                        when="2026-11-24",
                    )
                )
                pln2_path = Path(
                    RecordBuilder(target).plan(
                        title="Carry non-isolated companion backlog",
                        id6=pln2,
                        set="cmpset",
                        order=2,
                        slug="carry-non-iso",
                        status="executed",
                        disposition="executed",
                        from_backlog=bkl2,
                        when="2026-11-24",
                    )
                )
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(companion),
                        "add",
                        "--",
                        bkl2_path.relative_to(companion).as_posix(),
                        f"records/meta/{bkl2}.jsonl",
                        pln2_path.relative_to(companion).as_posix(),
                        f"records/meta/{pln2}.jsonl",
                    ],
                    env=env,
                    check=True,
                    capture_output=True,
                )
                subprocess.run(
                    ["git", "-C", str(companion), "commit", "-m", "seed non-isolated"],
                    env=env,
                    check=True,
                    capture_output=True,
                )
                item2: dict[str, Any] = {
                    "position": 2,
                    "id6": pln2,
                    "setid": "cmpset",
                    "from_backlog": bkl2,
                    "last_plan_path": str(pln2_path),
                    "configured_file": f".aw/records/plans/executed/{pln2_path.name}",
                    "attempts": [],
                }
                state["queue"].append(item2)
                oc_runipd.process_backlog_close(
                    run_dir, state, item2, lane_repo=None, lane_handle=None
                )
                bc2 = item2.get("backlog_close") or {}
                self.assertTrue(bc2.get("closed"), bc2)
                self.assertIsNotNone(bc2.get("commit"))
                self.assertNotIn("integrity", bc2, bc2)
                self.assertTrue(
                    (records_root / "backlog" / "done" / bkl2_path.name).is_file()
                )
                _ = artifact_meta  # keep import checked

    def test_backlog_close_release_gated_companion_closes_post_integration_via_coordinator(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            with _patched_env(env):
                bkl_id = "bkl201"
                pln_id = "pln201"
                rel_path = Path(
                    RecordBuilder(target).release(
                        title="Next release",
                        id6="rel201",
                        slug="v1-0",
                        status="planned",
                        when="2026-11-24",
                    )
                )
                bkl_path = Path(
                    RecordBuilder(target).backlog(
                        title="Release gated companion backlog",
                        id6=bkl_id,
                        slug="rel-gated",
                        status="graduated",
                        disposition="graduated",
                        blocks_release="next",
                        when="2026-11-24",
                    )
                )
                pln_path = Path(
                    RecordBuilder(target).plan(
                        title="Carry release-gated companion backlog",
                        id6=pln_id,
                        set="cmpset",
                        order=1,
                        slug="carry-rel-gated",
                        status="approved",
                        disposition="pending",
                        from_backlog=bkl_id,
                        blocks_release="next",
                        when="2026-11-24",
                    )
                )
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(companion),
                        "add",
                        "--",
                        rel_path.relative_to(companion).as_posix(),
                        "records/meta/rel201.jsonl",
                        bkl_path.relative_to(companion).as_posix(),
                        f"records/meta/{bkl_id}.jsonl",
                        pln_path.relative_to(companion).as_posix(),
                        f"records/meta/{pln_id}.jsonl",
                    ],
                    env=env,
                    check=True,
                    capture_output=True,
                )
                subprocess.run(
                    ["git", "-C", str(companion), "commit", "-m", "seed release-gated"],
                    env=env,
                    check=True,
                    capture_output=True,
                )

                wt, handle = _add_lane_worktree(target, pln_id, env)
                staged_pln = lane_containment.stage_companion_lane_artifact(
                    wt, pln_path, records_root
                )
                exec_dir = wt / ".aw" / "records" / "plans" / "executed"
                exec_dir.mkdir(parents=True, exist_ok=True)
                staged_exec = exec_dir / staged_pln.name
                staged_pln.rename(staged_exec)
                staged_exec.write_text(
                    staged_exec.read_text(encoding="utf-8").replace(
                        "status: approved", "status: executed", 1
                    ),
                    encoding="utf-8",
                )
                from agent_workflows import artifact_meta as _meta
                from agent_workflows import status_set as _ss

                lane_ctx = _ss._meta_context_for_record_path(wt, staged_exec)
                _meta.append(
                    pln_id,
                    [
                        {
                            "op": "transition",
                            "from": "approved",
                            "to": "executed",
                            "message": "finalized in lane",
                        },
                        {
                            "op": "finalize",
                            "changed_paths": [],
                            "scope_result": "within",
                            "out_of_scope_paths": [],
                            "widened_paths": [],
                            "items": [],
                            "turns": [],
                        },
                        {
                            "op": "unset",
                            "fields": ["approval"],
                        },
                        {
                            "op": "rename",
                            "path": f"plans/executed/{staged_pln.name}",
                            "verb": "rename",
                        },
                    ],
                    project_context=lane_ctx,
                    actor={"tool": "test"},
                )

                run_dir = records_root / "runs" / "run-bkl-relgate"
                run_dir.mkdir(parents=True, exist_ok=True)
                item: dict[str, Any] = {
                    "position": 1,
                    "id6": pln_id,
                    "setid": "cmpset",
                    "from_backlog": bkl_id,
                    "configured_file": f".aw/records/plans/pending/{pln_path.name}",
                    "attempts": [],
                }
                state: dict[str, Any] = {
                    "run_id": run_dir.name,
                    "repo": str(target),
                    "queue": [item],
                }
                target_head_before = subprocess.run(
                    ["git", "-C", str(target), "rev-parse", "HEAD"],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.strip()

                # Pre-integration close refuses release-gated item because uncommitted staged
                # carrier is not on target branch; live companion stays untouched.
                oc_runipd.process_backlog_close(
                    run_dir, state, item, lane_repo=wt, lane_handle=handle
                )
                self.assertFalse((item.get("backlog_close") or {}).get("closed"))
                self.assertTrue(bkl_path.is_file())

                # Integration routes the executed plan to companion/records/plans/executed/
                ok_r, reason_r, _kind_r, _sha_r, _routed = (
                    runner_shared.route_companion_lane_records(
                        target,
                        handle,
                        pln_id,
                        host_label="aw oc run",
                        run_id=run_dir.name,
                        action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
                        validate_review=False,
                    )
                )
                self.assertTrue(ok_r, reason_r)
                item["last_plan_path"] = str(
                    records_root / "plans" / "executed" / pln_path.name
                )

                # Post-integration coordinator close succeeds without touching target main
                runner_shared.perform_coordinator_backlog_close(
                    run_dir,
                    state,
                    item,
                    process_backlog_close=oc_runipd.process_backlog_close,
                )
                bc = item.get("backlog_close") or {}
                self.assertTrue(bc.get("closed"), bc)
                self.assertIsNotNone(bc.get("commit"))
                self.assertNotIn("integrity", bc, bc)
                self.assertTrue(
                    (records_root / "backlog" / "done" / bkl_path.name).is_file()
                )
                target_head_after = subprocess.run(
                    ["git", "-C", str(target), "rev-parse", "HEAD"],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.strip()
                self.assertEqual(target_head_after, target_head_before)

    @pytest.mark.core
    def test_read_zero_work_evidence_preserves_bool_dirty_without_type_error(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            with _patched_env(env):
                plan_src = _write_sample_plan(target, id6="zw0001", slug="zero-work")
                wt, handle = _add_lane_worktree(target, "zw0001", env)
                staged = lane_containment.stage_companion_lane_artifact(
                    wt, plan_src, records_root
                )
                # Dirty BOTH a tracked target file (making describe_lane["dirty"] == True)
                # AND the staged companion record
                (wt / "app.py").write_text("VALUE = 99\n", encoding="utf-8")
                staged.write_text(
                    staged.read_text(encoding="utf-8") + "\n<!-- edited -->\n",
                    encoding="utf-8",
                )

                run_dir = records_root / "runs" / "run-zw-test"
                run_dir.mkdir(parents=True, exist_ok=True)
                item: dict[str, Any] = {"position": 1, "id6": "zw0001"}
                attempt: dict[str, Any] = {
                    "worktree_lane_id": handle.lane_id,
                    "worktree_base": handle.base_commit,
                    "worktree": str(wt),
                }
                _outcome_written, lane_info = runner_shared.read_zero_work_evidence(
                    target, run_dir, item, attempt
                )
                self.assertIsNotNone(lane_info)
                assert lane_info is not None
                self.assertIs(lane_info["dirty"], True)
                self.assertIsInstance(lane_info["dirty"], bool)
                self.assertIn(
                    f".aw/records/plans/pending/{plan_src.name}",
                    lane_info.get("companion_dirty_paths") or [],
                )
                self.assertGreaterEqual(int(lane_info.get("dirty_count") or 0), 1)

    @pytest.mark.core
    def test_review_findings_discovers_staged_companion_reviews_and_unblocks_spec_set_reviewed(
        self,
    ) -> None:
        from agent_workflows import cli, review_findings

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            with _patched_env(env):
                spec_id = "spc501"
                spec_path = Path(
                    RecordBuilder(target).spec(
                        title="Staged spec review test",
                        id6=spec_id,
                        set=spec_id,
                        slug="staged-spec-rev",
                        status="to-review",
                        disposition="to-review",
                        when="2026-11-24",
                    )
                )
                wt, _handle = _add_lane_worktree(target, spec_id, env)
                staged_spec = lane_containment.stage_companion_lane_artifact(
                    wt, spec_path, records_root
                )
                staged_rev_name = review_findings.build_review_name(
                    date="20261124",
                    set_id=spec_id,
                    order=1,
                    subject_id6=spec_id,
                    slug="staged-spec-rev",
                )
                staged_rev = wt / ".aw" / "records" / "reviews" / staged_rev_name
                review_findings.write_review(
                    staged_rev,
                    subject_id=spec_id,
                    subject_type="spec",
                    reviewed_at="2026-11-24",
                    reviewer="tester",
                    verdict="APPROVE",
                    rounds=(
                        review_findings.Round(
                            number=1,
                            findings=(
                                review_findings.Finding(
                                    id="SR-001",
                                    severity="low",
                                    scope="spec",
                                    area="clarity",
                                    evidence="spec:1",
                                    finding="Minor typo",
                                    remediation_risk="low",
                                    decision="fixed",
                                    resolution="Fixed",
                                ),
                            ),
                            decisions=(),
                        ),
                    ),
                )

                rdirs = review_findings.review_dirs(wt)
                self.assertEqual(
                    rdirs[0].resolve(),
                    (wt / ".aw" / "records" / "reviews").resolve(),
                )
                found_paths, _kinds = review_findings._cached_subject_review_files(
                    wt, spec_id
                )
                self.assertIn(staged_rev.resolve(), [p.resolve() for p in found_paths])

                # `aw specs set reviewed` succeeds against staged lane copy without touching live companion
                rc = cli.main(
                    [
                        "specs",
                        "set",
                        "reviewed",
                        str(staged_spec),
                        "--message",
                        "spec review passed",
                        "--no-commit",
                        "--dir",
                        str(wt),
                    ]
                )
                self.assertEqual(rc, 0)
                self.assertTrue(
                    (
                        wt / ".aw" / "records" / "specs" / "reviewed" / spec_path.name
                    ).is_file()
                )
                # Live companion spec remains untouched in to-review/
                self.assertTrue(spec_path.is_file())
                assert_field(spec_path, "status", "to-review")

    def test_promote_reviewed_orchestrator_readiness_and_rereview_demote_stay_in_lane(
        self,
    ) -> None:
        from unittest import mock
        from agent_workflows import artifact_meta, orchestrator_readiness

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            with _patched_env(env):
                # 1. _promote_reviewed_plan reads staged meta/<id6>.jsonl and leaves live companion untouched
                pid = "prm601"
                plan_src = _write_sample_plan(
                    target, id6=pid, slug="promote-staged", status="to-review"
                )
                wt, _handle = _add_lane_worktree(target, pid, env)
                staged_plan = lane_containment.stage_companion_lane_artifact(
                    wt, plan_src, records_root
                )
                # Record review + readiness ONLY in staged lane meta log (NOT live companion)
                from agent_workflows import status_set as _ss

                lane_ctx = _ss._meta_context_for_record_path(wt, staged_plan)
                artifact_meta.append(
                    pid,
                    [
                        {
                            "op": "review",
                            "review_kind": "gate",
                            "reviewer": "tester",
                            "round": 1,
                            "verdict": "APPROVE",
                            "readiness": "go-pending-approval",
                            "message": "APPROVED",
                        }
                    ],
                    project_context=lane_ctx,
                    actor={"tool": "test"},
                )
                promoted = runner_shared._promote_reviewed_plan(
                    wt,
                    {
                        "id6": pid,
                        "configured_file": f".aw/records/plans/pending/{plan_src.name}",
                    },
                    staged_plan.read_text(encoding="utf-8"),
                )
                self.assertEqual(promoted, "reviewed")
                assert_field(staged_plan, "status", "reviewed")
                assert_field(plan_src, "status", "to-review")

                # 2. handle_review_orchestrator_readiness demotes staged plan without git add/commit on target lane
                oid = "orc602"
                orch_src = Path(
                    RecordBuilder(target).plan(
                        title="Orchestrator readiness test",
                        id6=oid,
                        set="cmpset",
                        order=0,
                        slug="orch-ready",
                        status="to-review",
                        disposition="pending",
                        plan_role="orchestrator",
                        when="2026-11-24",
                    )
                )
                wt_o, handle_o = _add_lane_worktree(target, oid, env)
                staged_orch = lane_containment.stage_companion_lane_artifact(
                    wt_o, orch_src, records_root
                )
                _transition_staged_record(
                    wt_o,
                    staged_orch,
                    oid,
                    from_status="to-review",
                    to_status="reviewed",
                )
                run_dir = records_root / "runs" / "run-orch-readiness"
                run_dir.mkdir(parents=True, exist_ok=True)
                fake_finding = type(
                    "_F", (), {"subject": oid, "detail": "child coverage missing"}
                )()
                fake_readiness = type(
                    "_R", (), {"ready": False, "findings": [fake_finding]}
                )()
                o_item: dict[str, Any] = {
                    "position": 1,
                    "id6": oid,
                    "setid": "cmpset",
                    "action": "review",
                    "configured_file": f".aw/records/plans/pending/{orch_src.name}",
                }
                o_state: dict[str, Any] = {
                    "run_id": run_dir.name,
                    "repo": str(target),
                    "queue": [o_item],
                    "options": {"retry_budget": 0},
                }
                with mock.patch.object(
                    orchestrator_readiness,
                    "review_readiness",
                    return_value=fake_readiness,
                ):
                    res_o = runner_shared.handle_review_orchestrator_readiness(
                        tree=wt_o,
                        item=o_item,
                        attempt={},
                        state=o_state,
                        run_dir=run_dir,
                        attempt_no=1,
                        raw_launcher=lambda *_a, **_kw: None,
                        host_labels=runner_shared.OC_HOST_LABELS,
                        tracker=None,
                        work_dir=str(wt_o),
                        wt_handle=handle_o,
                        plan_path=orch_src,
                        disposition="reviewed",
                        exit_code=0,
                        save_state=lambda *_a: None,
                        append_jsonl=lambda *_a: None,
                    )
                self.assertTrue(res_o.refused)
                assert_field(staged_orch, "status", "to-review")
                # Live companion untouched and target lane had no git commit
                assert_field(orch_src, "status", "to-review")
                self.assertEqual(
                    subprocess.run(
                        ["git", "-C", str(wt_o), "rev-parse", "HEAD"],
                        env=env,
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout.strip(),
                    handle_o.base_commit,
                )

                # 3. execute_item_core re-review demote stages first, mutates only lane copy, keeps overwrite=False
                rr_id = "rrv603"
                rr_src = _write_sample_plan(
                    target, id6=rr_id, slug="rereview-demote", status="reviewed"
                )
                rr_run = records_root / "runs" / "run-rereview-demote"
                rr_run.mkdir(parents=True, exist_ok=True)
                rr_item: dict[str, Any] = {
                    "position": 1,
                    "id6": rr_id,
                    "setid": "cmpset",
                    "action": "review",
                    "rereview": True,
                    "configured_file": f".aw/records/plans/pending/{rr_src.name}",
                    "status": "queued",
                    "attempts": [],
                }
                rr_state: dict[str, Any] = {
                    "run_id": rr_run.name,
                    "repo": str(target),
                    "queue": [rr_item],
                    "options": {"isolate_review": True},
                }
                observed: dict[str, Any] = {}

                def _fake_reviewer(
                    _prompt_path: Path,
                    work_dir: Path | None,
                    _tracker: object,
                    _plan_path: Path,
                    _attempt_no: int,
                    _session_id: str | None,
                    _use_continue: bool,
                ) -> tuple[int, str | None, Path, list[str]]:
                    assert work_dir is not None
                    staged_p = (
                        Path(work_dir)
                        / ".aw"
                        / "records"
                        / "plans"
                        / "pending"
                        / rr_src.name
                    )
                    observed["staged_status"] = runner_shared._read_plan_status(
                        Path(work_dir), staged_p, id6=rr_id
                    )
                    observed["live_status"] = runner_shared._read_plan_status(
                        target, rr_src, id6=rr_id
                    )
                    log_p = rr_run / "rr.log"
                    log_p.write_text("reviewed\n", encoding="utf-8")
                    return 1, "sess-rr", log_p, ["fake"]

                runner_shared.execute_item_core(
                    rr_run,
                    rr_state,
                    rr_item,
                    recovery=False,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_fake_reviewer,
                    spawn_verifier=_fake_reviewer,
                    raw_launcher=lambda *_a, **_kw: (0, None, rr_run / "raw.log", []),
                    run_suite_check=lambda _p, _l: None,
                    process_backlog_close=lambda *_a, **_kw: None,
                    driver_module=oc_runipd,
                )
                self.assertEqual(observed.get("staged_status"), "to-review")
                self.assertEqual(observed.get("live_status"), "reviewed")

    def test_carrier_verification_retirement_shared_commit_durable_carrier_and_spec_anchor_runs(
        self,
    ) -> None:
        from unittest import mock
        from agent_workflows import review_findings, spec_citations

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            with _patched_env(env):
                # 1. perform_carrier_verification overlays staged pending plan edits (- Carrier-Evidence:)
                finished_id = "fin701"
                pending_id = "pnd702"
                _write_sample_plan(
                    target,
                    id6=finished_id,
                    slug="finished",
                    status="executed",
                    disposition="executed",
                )
                pending_src = _write_sample_plan(
                    target,
                    id6=pending_id,
                    slug="points-at-fin",
                    status="approved",
                    deferred_block=f"- Follow-up work.\n  - Carrier: {finished_id}",
                )
                wt_cv, _h_cv = _add_lane_worktree(target, finished_id, env)
                staged_pnd = lane_containment.stage_companion_lane_artifact(
                    wt_cv, pending_src, records_root
                )
                # Agent edits ONLY the staged lane copy to add Carrier-Evidence
                staged_pnd.write_text(
                    staged_pnd.read_text(encoding="utf-8").replace(
                        f"- Carrier: {finished_id}",
                        f"- Carrier: {finished_id}\n  - Carrier-Evidence: .aw/records/plans/executed/20261121-cmpset-01-{finished_id}-finished.ipd.md",
                    ),
                    encoding="utf-8",
                )
                cv_run = records_root / "runs" / "run-cv"
                cv_run.mkdir(parents=True, exist_ok=True)
                cv_item: dict[str, Any] = {"position": 1, "id6": finished_id}
                cv_att: dict[str, Any] = {}
                remaining = runner_shared.perform_carrier_verification(
                    target_repo=wt_cv,
                    b_id6=finished_id,
                    item=cv_item,
                    attempt=cv_att,
                    state={
                        "repo": str(target),
                        "run_id": cv_run.name,
                        "queue": [cv_item],
                    },
                    run_dir=cv_run,
                    plan_path=staged_pnd,
                    attempt_no=1,
                    raw_launcher=lambda *_a, **_kw: None,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    tracker=None,
                    work_dir=wt_cv,
                )
                self.assertEqual(remaining, [])
                self.assertNotIn("refusal", cv_item)

                # 2. reconcile_disposition detects in-lane companion retirement
                ret_id = "ret703"
                ret_src = _write_sample_plan(
                    target, id6=ret_id, slug="retire-me", status="approved"
                )
                wt_ret, _h_ret = _add_lane_worktree(target, ret_id, env)
                staged_ret = lane_containment.stage_companion_lane_artifact(
                    wt_ret, ret_src, records_root
                )
                sup_dir = wt_ret / ".aw" / "records" / "plans" / "superseded"
                sup_dir.mkdir(parents=True, exist_ok=True)
                staged_ret.rename(sup_dir / staged_ret.name)
                ret_disp, _ = runner_shared.reconcile_disposition(
                    target,
                    {
                        "position": 1,
                        "id6": ret_id,
                        "action": "execute",
                        "configured_file": f".aw/records/plans/pending/{ret_src.name}",
                    },
                    cv_run,
                    0,
                    plan_repo=wt_ret,
                )
                self.assertEqual(ret_disp, runner_shared.RETIRED_STATUS)

                # 3. commit_review_shared_output commits in companion git repo
                rev_id = "shr704"
                rev_plan = _write_sample_plan(
                    target, id6=rev_id, slug="shared-rev", status="reviewed"
                )
                rev_file = (
                    records_root
                    / "reviews"
                    / review_findings.build_review_name(
                        date="20261124",
                        set_id="cmpset",
                        order=1,
                        subject_id6=rev_id,
                        slug="shared-rev",
                    )
                )
                review_findings.write_review(
                    rev_file,
                    subject_id=rev_id,
                    subject_type="ipd",
                    reviewed_at="2026-11-24",
                    reviewer="tester",
                    verdict="APPROVE",
                    rounds=(
                        review_findings.Round(number=1, findings=(), decisions=()),
                    ),
                )
                sha_sh, paths_sh = runner_shared.commit_review_shared_output(
                    target,
                    rev_id,
                    host_label="aw oc run",
                    allowed_paths=[rev_plan, rev_file],
                    run_id=cv_run.name,
                )
                self.assertIsNotNone(sha_sh)
                self.assertTrue(any(rev_id in p for p in paths_sh), paths_sh)

                # 4. check_review_lane_artifacts durable-carrier overlay:
                # accepts newly created non-terminal backlog & plan carriers, rejects spec & terminal items
                wt_dc, handle_dc = _add_lane_worktree(target, "dc705", env)
                # Newly created non-terminal staged backlog & plan carriers in lane ONLY
                staged_bkl = (
                    wt_dc
                    / ".aw"
                    / "records"
                    / "backlog"
                    / "open"
                    / "20261124-bko705-open-carrier.backlog.md"
                )
                staged_bkl.parent.mkdir(parents=True, exist_ok=True)
                staged_bkl.write_text(
                    "---\nid: bko705\nstatus: open\n---\n# Open carrier\n",
                    encoding="utf-8",
                )
                staged_abandoned_bkl = (
                    wt_dc
                    / ".aw"
                    / "records"
                    / "backlog"
                    / "parked"
                    / "20261124-bkw705-parked-carrier.backlog.md"
                )
                staged_abandoned_bkl.parent.mkdir(parents=True, exist_ok=True)
                staged_abandoned_bkl.write_text(
                    "---\nid: bkw705\nstatus: parked\n---\n# Parked terminal carrier\n",
                    encoding="utf-8",
                )
                staged_done_bkl = (
                    wt_dc
                    / ".aw"
                    / "records"
                    / "backlog"
                    / "done"
                    / "20261124-bkd705-done-carrier.backlog.md"
                )
                staged_done_bkl.parent.mkdir(parents=True, exist_ok=True)
                staged_done_bkl.write_text(
                    "---\nid: bkd705\nstatus: done\n---\n# Done carrier\n",
                    encoding="utf-8",
                )
                staged_spec_c = (
                    wt_dc
                    / ".aw"
                    / "records"
                    / "specs"
                    / "to-review"
                    / "20261124-spc705-01-spc705-spec-not-carrier.spec.md"
                )
                staged_spec_c.parent.mkdir(parents=True, exist_ok=True)
                staged_spec_c.write_text(
                    "---\nid: spc705\nstatus: to-review\n---\n# Spec\n",
                    encoding="utf-8",
                )
                staged_pln_c = (
                    wt_dc
                    / ".aw"
                    / "records"
                    / "plans"
                    / "pending"
                    / "20261124-cmpset-02-plo705-pending-carrier.ipd.md"
                )
                staged_pln_c.parent.mkdir(parents=True, exist_ok=True)
                staged_pln_c.write_text(
                    "---\nid: plo705\nstatus: to-review\n---\n# Pending carrier\n",
                    encoding="utf-8",
                )

                good_plan = _write_sample_plan(
                    target,
                    id6="dc705a",
                    slug="good-lane-carriers",
                    deferred_block=(
                        "- Open backlog follow-up.\n  - Carrier: bko705\n"
                        "- Pending plan follow-up.\n  - Carrier: plo705"
                    ),
                )
                staged_good = lane_containment.stage_companion_lane_artifact(
                    wt_dc, good_plan, records_root
                )
                ok_g, reason_g = runner_shared.check_review_lane_artifacts(
                    target, handle_dc, [staged_good.relative_to(wt_dc).as_posix()]
                )
                self.assertTrue(ok_g, reason_g)

                # Terminal abandoned (wont-do) backlog item must still be refused as error
                bad_abandoned_plan = _write_sample_plan(
                    target,
                    id6="dc705b",
                    slug="terminal-carrier",
                    deferred_block="- Abandoned item.\n  - Carrier: bkw705",
                )
                staged_bad_abandoned = lane_containment.stage_companion_lane_artifact(
                    wt_dc, bad_abandoned_plan, records_root
                )
                ok_bd, reason_bd = runner_shared.check_review_lane_artifacts(
                    target,
                    handle_dc,
                    [staged_bad_abandoned.relative_to(wt_dc).as_posix()],
                )
                self.assertFalse(ok_bd, reason_bd)

                # Terminal finished (done) backlog item keeps its real `done` status in carrier_index
                # so evaluate_durable_carrier flags check.ipd-carrier-finished-unverified
                from agent_workflows import check_engine as _ce

                lane_cidx = runner_shared._build_lane_carrier_index(target, wt_dc)
                self.assertEqual(
                    lane_cidx.get("bkd705", [("", None, "")])[0][1], "done"
                )
                fin_drifts = _ce.evaluate_durable_carrier(
                    target,
                    plan_path=Path(
                        ".aw/records/plans/pending/20261124-cmpset-01-dc705d-fin.ipd.md"
                    ),
                    plan_text=(
                        "---\nid: dc705d\nstatus: to-review\n---\n"
                        "# IPD: Finished carrier\n\n## Deferred / out of scope (with reason)\n\n"
                        "- Done item.\n  - Carrier: bkd705\n"
                    ),
                    carrier_index=lane_cidx,
                )
                self.assertTrue(
                    any(
                        d.rule == "check.ipd-carrier-finished-unverified"
                        for d in fin_drifts
                    ),
                    fin_drifts,
                )

                # Newly created .spec.md must NOT be accepted as a carrier
                bad_spec_plan = _write_sample_plan(
                    target,
                    id6="dc705c",
                    slug="spec-carrier",
                    deferred_block="- Spec item.\n  - Carrier: spc705",
                )
                staged_bad_spec = lane_containment.stage_companion_lane_artifact(
                    wt_dc, bad_spec_plan, records_root
                )
                ok_bs, reason_bs = runner_shared.check_review_lane_artifacts(
                    target, handle_dc, [staged_bad_spec.relative_to(wt_dc).as_posix()]
                )
                self.assertFalse(ok_bs, reason_bs)

                # 5. integrate_lane_branch spec-anchor-check-unknown writes under state_root(runs_repo_root(repo))
                # Ensure exactly 1 run dir under companion records/runs/
                runs_root = records_root / "runs"
                for existing_run in list(runs_root.iterdir()):
                    shutil.rmtree(existing_run)
                solo_run = runs_root / "run-solo-anchor"
                solo_run.mkdir(parents=True, exist_ok=True)
                wt_anc, handle_anc = _add_lane_worktree(target, "anc706", env)
                (wt_anc / "app.py").write_text("VALUE = 706\n", encoding="utf-8")
                subprocess.run(
                    ["git", "-C", str(wt_anc), "add", "app.py"], env=env, check=True
                )
                subprocess.run(
                    ["git", "-C", str(wt_anc), "commit", "-m", "anc706 edit"],
                    env=env,
                    check=True,
                )
                unknown_res = type(
                    "_AnchorUnknown",
                    (),
                    {"status": "unknown", "reason": "probe skipped"},
                )()
                with mock.patch.object(
                    spec_citations, "new_stale_anchors", return_value=unknown_res
                ):
                    ok_a, reason_a, _kind_a = oc_runipd.integrate_lane_branch(
                        target,
                        handle_anc,
                        "anc706",
                        lambda _diff, _files: True,
                    )
                self.assertTrue(ok_a, reason_a)
                self.assertTrue((solo_run / "events.jsonl").is_file())
                evs = [
                    json.loads(ln)
                    for ln in (solo_run / "events.jsonl")
                    .read_text(encoding="utf-8")
                    .splitlines()
                    if ln.strip()
                ]
                self.assertTrue(
                    any(
                        e.get("event") == "spec-anchor-check-unknown"
                        and e.get("id6") == "anc706"
                        for e in evs
                    ),
                    evs,
                )

    def test_unupgraded_companion_teardown_clean_when_digests_match_and_preserved_when_unrouted(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"
            # Simulate an un-upgraded companion repo lacking `/records/` and `/state/` in .aw/.gitignore
            (target / ".aw" / ".gitignore").write_text(
                "/config/local.json\n", encoding="utf-8"
            )
            subprocess.run(
                ["git", "-C", str(target), "add", ".aw/.gitignore"], env=env, check=True
            )
            subprocess.run(
                ["git", "-C", str(target), "commit", "-m", "un-upgraded gitignore"],
                env=env,
                check=True,
            )

            with _patched_env(env):
                plan_src = _write_sample_plan(
                    target, id6="td801a", slug="teardown-test"
                )
                wt, handle = _add_lane_worktree(target, "td801a", env)
                staged = lane_containment.stage_companion_lane_artifact(
                    wt, plan_src, records_root
                )
                # Confirm no lane-input manifest revision exists
                self.assertIsNone(lane_containment.latest_lane_input_revision(wt))

                run_dir = records_root / "runs" / "run-td-unup"
                run_dir.mkdir(parents=True, exist_ok=True)
                item: dict[str, Any] = {"position": 1, "id6": "td801a"}

                # 1. Digest matches baseline -> classified True (clean teardown authorized)
                inv_clean = lane_containment.inventory_lane(
                    lane_root=wt,
                    run_dir=run_dir,
                    item=item,
                    branch=handle.branch,
                )
                self.assertTrue(inv_clean.classified, inv_clean.as_dict())
                self.assertEqual(inv_clean.unknown_untracked, ())

                # 2. Unrouted edit changes digest -> classified False (preserved per R5.5)
                staged.write_text(
                    staged.read_text(encoding="utf-8") + "\nunrouted edit\n",
                    encoding="utf-8",
                )
                inv_dirty = lane_containment.inventory_lane(
                    lane_root=wt,
                    run_dir=run_dir,
                    item=item,
                    branch=handle.branch,
                )
                self.assertFalse(inv_dirty.classified, inv_dirty.as_dict())
                self.assertIn(
                    f".aw/records/plans/pending/{plan_src.name}",
                    inv_dirty.unknown_untracked,
                )

                # 3. After routing refreshes baseline -> classified True again
                ok_r, reason_r, _k, _sha, _routed = (
                    runner_shared.route_companion_lane_records(
                        target,
                        handle,
                        "td801a",
                        host_label="aw oc run",
                        run_id=run_dir.name,
                        action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
                        validate_review=False,
                    )
                )
                self.assertTrue(ok_r, reason_r)
                inv_routed = lane_containment.inventory_lane(
                    lane_root=wt,
                    run_dir=run_dir,
                    item=item,
                    branch=handle.branch,
                )
                self.assertTrue(inv_routed.classified, inv_routed.as_dict())

                # 4. Newly created unrouted file under .aw/records/ -> preserved
                extra = wt / ".aw" / "records" / "notes" / "unrouted.md"
                extra.parent.mkdir(parents=True, exist_ok=True)
                extra.write_text("unrouted note\n", encoding="utf-8")
                inv_extra = lane_containment.inventory_lane(
                    lane_root=wt,
                    run_dir=run_dir,
                    item=item,
                    branch=handle.branch,
                )
                self.assertFalse(inv_extra.classified, inv_extra.as_dict())
                self.assertIn(
                    ".aw/records/notes/unrouted.md", inv_extra.unknown_untracked
                )

                # 5. Symlink component under .aw/records/ is never treated as driver-written -> preserved
                extra.unlink()
                sym_target = td_path / "outside_secret.md"
                sym_target.write_text("outside\n", encoding="utf-8")
                sym_path = (
                    wt / ".aw" / "records" / "plans" / "pending" / "linked.ipd.md"
                )
                sym_path.symlink_to(sym_target)
                baseline_with_sym = lane_containment.read_companion_staged_baseline(wt)
                baseline_with_sym["plans/pending/linked.ipd.md"] = (
                    lane_containment._sha256_file(sym_target)
                )
                lane_containment.write_companion_staged_baseline(wt, baseline_with_sym)
                inv_sym = lane_containment.inventory_lane(
                    lane_root=wt,
                    run_dir=run_dir,
                    item=item,
                    branch=handle.branch,
                )
                self.assertFalse(inv_sym.classified, inv_sym.as_dict())
                self.assertIn(
                    ".aw/records/plans/pending/linked.ipd.md", inv_sym.unknown_untracked
                )


class CompanionScopePathsStagingTests(unittest.TestCase):
    """IPD 34joh-kip23 E-03 / V-03: companion Scope-Paths staging, routing, retry, and containment."""

    def test_execute_item_core_stages_companion_scope_paths_and_routes_edits_round_trip(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)

            with _patched_env(env):
                # Seed an executed plan (matched via recursive glob, mirroring 57d38a -> p1f3dc)
                # and an untouched sibling executed plan (matched via exact logical path).
                exec_target_src = Path(
                    RecordBuilder(target).plan(
                        title="Remote CLI tests",
                        id6="p1f3dc",
                        set="perf-opt",
                        order=3,
                        slug="remote-cli-tests",
                        when="2026-11-21",
                        status="executed",
                        disposition="executed",
                        scope_paths="app.py",
                        history=["- 2026-11-21 executed (test): completed."],
                    )
                )
                untouched_src = Path(
                    RecordBuilder(target).plan(
                        title="Untouched sibling",
                        id6="unt444",
                        set="cmpset",
                        order=2,
                        slug="untouched-sibling",
                        when="2026-11-21",
                        status="executed",
                        disposition="executed",
                        scope_paths="app.py",
                        history=["- 2026-11-21 executed (test): completed."],
                    )
                )
                active_scope = (
                    "app.py, "
                    ".aw/records/plans/**/20261121-perf-opt-03-p1f3dc-*.ipd.md, "
                    f".aw/records/plans/executed/{untouched_src.name}"
                )
                active_plan_src = Path(
                    RecordBuilder(target).plan(
                        title="Followup note plan",
                        id6="57d38a",
                        set="perf-opt",
                        order=4,
                        slug="followup-note",
                        when="2026-11-24",
                        status="approved",
                        disposition="pending",
                        readiness="go-pending-approval",
                        approval="2026-11-24, human: approved",
                        scope_paths=active_scope,
                        highest_e_allocated="01",
                        history=[
                            "- 2026-11-24 /plan-review (test): APPROVED",
                            "- 2026-11-24 approved (test): approved.",
                        ],
                    )
                )
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(companion),
                        "add",
                        "--",
                        f"records/plans/executed/{exec_target_src.name}",
                        "records/meta/p1f3dc.jsonl",
                        f"records/plans/executed/{untouched_src.name}",
                        "records/meta/unt444.jsonl",
                        f"records/plans/pending/{active_plan_src.name}",
                        "records/meta/57d38a.jsonl",
                    ],
                    env=env,
                    check=True,
                    capture_output=True,
                )
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(companion),
                        "commit",
                        "-m",
                        "seed companion scope-paths plans",
                    ],
                    env=env,
                    check=True,
                    capture_output=True,
                )
                main_head_before = _git_head(target, env)
                comp_head_before = _git_head(companion, env)
                untouched_bytes_before = untouched_src.read_bytes()

                run_dir = td_path / "run-20261209T120000Z-5738"
                run_dir.mkdir(parents=True, exist_ok=True)
                item: dict[str, Any] = {
                    "position": 1,
                    "id6": "57d38a",
                    "setid": "perf-opt",
                    "action": "execute",
                    "artifact_type": "ipd",
                    "configured_file": f".aw/records/plans/pending/{active_plan_src.name}",
                    "status": "queued",
                    "attempts": [],
                }
                state: dict[str, Any] = {
                    "run_id": run_dir.name,
                    "repo": str(target),
                    "queue": [item],
                    "options": {
                        "isolate_worktree": True,
                        "self_finalize": True,
                        "validate": False,
                        "keep_worktrees": True,
                    },
                }

                observed: dict[str, Any] = {}
                history_note = "- 2026-12-09 note (57d38a): confirmed companion Scope-Paths staging."

                def _fake_spawn_executor(
                    prompt_path: Path,
                    work_dir: Path | None,
                    _tracker: Any,
                    _plan_path: Path,
                    attempt_no: int,
                    _session_id: str | None,
                    _use_continue: bool,
                ) -> tuple[int, str | None, Path, list[str]]:
                    assert work_dir is not None
                    wt = Path(work_dir)
                    prompt_text = Path(prompt_path).read_text(encoding="utf-8")
                    observed["outside"] = lane_containment.absolute_paths_outside_lane(
                        prompt_text, wt
                    )
                    observed["work_dir"] = wt

                    staged_target = (
                        wt
                        / ".aw"
                        / "records"
                        / "plans"
                        / "executed"
                        / exec_target_src.name
                    )
                    staged_target_meta = (
                        wt / ".aw" / "records" / "meta" / "p1f3dc.jsonl"
                    )
                    staged_untouched = (
                        wt
                        / ".aw"
                        / "records"
                        / "plans"
                        / "executed"
                        / untouched_src.name
                    )
                    staged_untouched_meta = (
                        wt / ".aw" / "records" / "meta" / "unt444.jsonl"
                    )
                    baseline = lane_containment.read_companion_staged_baseline(wt)

                    observed["staged_target_exists"] = (
                        staged_target.is_file() and not staged_target.is_symlink()
                    )
                    observed["staged_target_meta_exists"] = (
                        staged_target_meta.is_file()
                        and not staged_target_meta.is_symlink()
                    )
                    observed["staged_untouched_exists"] = (
                        staged_untouched.is_file() and not staged_untouched.is_symlink()
                    )
                    observed["staged_untouched_meta_exists"] = (
                        staged_untouched_meta.is_file()
                        and not staged_untouched_meta.is_symlink()
                    )
                    observed["baseline_keys"] = set(baseline.keys())
                    observed["baseline_target_matches"] = (
                        baseline.get(f"plans/executed/{exec_target_src.name}")
                        == lane_containment._sha256_file(staged_target)
                        if staged_target.is_file()
                        else False
                    )
                    observed["baseline_target_meta_matches"] = (
                        baseline.get("meta/p1f3dc.jsonl")
                        == lane_containment._sha256_file(staged_target_meta)
                        if staged_target_meta.is_file()
                        else False
                    )
                    observed["baseline_untouched_matches"] = (
                        baseline.get(f"plans/executed/{untouched_src.name}")
                        == lane_containment._sha256_file(staged_untouched)
                        if staged_untouched.is_file()
                        else False
                    )

                    # Append dated Workflow history note to staged executed plan; leave sibling untouched
                    staged_target.write_text(
                        staged_target.read_text(encoding="utf-8")
                        + f"\n## Workflow history\n\n{history_note}\n",
                        encoding="utf-8",
                    )

                    # Commit a normal target-repo edit on the lane branch
                    (wt / "app.py").write_text("VALUE = 42\n", encoding="utf-8")
                    subprocess.run(
                        ["git", "-C", str(wt), "add", "--", "app.py"],
                        env=env,
                        check=True,
                        capture_output=True,
                    )
                    subprocess.run(
                        [
                            "git",
                            "-C",
                            str(wt),
                            "commit",
                            "-m",
                            "work(57d38a): update app.py",
                        ],
                        env=env,
                        check=True,
                        capture_output=True,
                    )

                    # Write lane-side outcome JSON
                    sub_root = lane_containment.lane_submission_root(
                        wt, run_dir.name, item, attempt=attempt_no
                    )
                    out_p = (
                        sub_root
                        / "outcomes"
                        / f"{lane_containment.item_slug(item)}.json"
                    )
                    out_p.parent.mkdir(parents=True, exist_ok=True)
                    lane_head = _git_head(wt, env)
                    out_p.write_text(
                        json.dumps(
                            {
                                "schema_version": 1,
                                "run_id": run_dir.name,
                                "position": 1,
                                "id6": "57d38a",
                                "setid": "perf-opt",
                                "disposition": "partial",
                                "summary": "Updated app.py and appended history note to p1f3dc.",
                                "starting_head": main_head_before,
                                "ending_head": lane_head,
                                "commits": [lane_head],
                                "files_changed": ["app.py"],
                                "tests": [],
                                "decision_ids": [],
                                "deferred_question_ids": [],
                                "incomplete_requirements": [],
                                "defect_report": {
                                    "state": "none-found",
                                    "findings": [],
                                },
                                "partial_work_location": None,
                                "recommended_next_action": "integrate",
                                "pushed": False,
                            },
                            indent=2,
                        )
                        + "\n",
                        encoding="utf-8",
                    )
                    log_p = run_dir / "57d38a.log"
                    log_p.write_text("done\n", encoding="utf-8")
                    return 0, "sess-57d38a", log_p, ["fake-host"]

                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=False,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_fake_spawn_executor,
                    spawn_verifier=_fake_spawn_executor,
                    raw_launcher=lambda *_a, **_kw: (0, None, run_dir / "raw.log", []),
                    run_suite_check=lambda _p, _l: None,
                    process_backlog_close=lambda *_a, **_kw: None,
                    driver_module=oc_runipd,
                )

                # Pre-turn staging and baseline invariants verified before worker ran
                self.assertEqual(observed.get("outside"), [])
                self.assertTrue(observed.get("staged_target_exists"))
                self.assertTrue(observed.get("staged_target_meta_exists"))
                self.assertTrue(observed.get("staged_untouched_exists"))
                self.assertTrue(observed.get("staged_untouched_meta_exists"))
                self.assertTrue(observed.get("baseline_target_matches"))
                self.assertTrue(observed.get("baseline_target_meta_matches"))
                self.assertTrue(observed.get("baseline_untouched_matches"))

                # Integrate lane branch -> routes modified companion record and merges app.py
                last_attempt = item["attempts"][-1]
                wt = Path(last_attempt["worktree"])
                handle = worktree_lease.WorktreeHandle(
                    lane_id=str(last_attempt["worktree_lane_id"]),
                    path=wt,
                    branch=str(last_attempt["worktree_branch"]),
                    base_commit=str(last_attempt["worktree_base"]),
                )
                ok, reason, kind = oc_runipd.integrate_lane_branch(
                    target, handle, "57d38a", _passing_validation_runner
                )
                self.assertTrue(ok, reason)
                self.assertEqual(kind, "integrated")

                # Target repo got app.py and zero .aw/records/ paths
                self.assertEqual(
                    (target / "app.py").read_text(encoding="utf-8"), "VALUE = 42\n"
                )
                target_tree = subprocess.run(
                    ["git", "-C", str(target), "ls-tree", "-r", "--name-only", "HEAD"],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.splitlines()
                self.assertFalse(
                    any(
                        p == ".aw/records" or p.startswith(".aw/records/")
                        for p in target_tree
                    ),
                    target_tree,
                )

                # Companion repo committed ONLY the edited executed plan, NOT the untouched sibling
                self.assertNotEqual(_git_head(companion, env), comp_head_before)
                self.assertIn(history_note, exec_target_src.read_text(encoding="utf-8"))
                self.assertEqual(untouched_src.read_bytes(), untouched_bytes_before)
                comp_files = [
                    p
                    for p in subprocess.run(
                        [
                            "git",
                            "-C",
                            str(companion),
                            "show",
                            "--name-only",
                            "--format=",
                            "HEAD",
                        ],
                        env=env,
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout.splitlines()
                    if p.strip()
                ]
                self.assertIn(
                    f"records/plans/executed/{exec_target_src.name}", comp_files
                )
                self.assertNotIn(
                    f"records/plans/executed/{untouched_src.name}", comp_files
                )

                # Lane inventory classifies all untouched and routed staged files as clean
                inv = lane_containment.inventory_lane(
                    lane_root=wt,
                    run_dir=run_dir,
                    item=item,
                    branch=handle.branch,
                )
                self.assertTrue(inv.classified, inv.as_dict())
                self.assertEqual(inv.unknown_untracked, ())

    def test_stage_companion_scope_paths_legacy_inline_retry_and_containment_guards(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            # Outside files/dirs that must NEVER escape into the lane
            outside_file = td_path / "outside_secret.md"
            outside_file.write_text("TOP SECRET\n", encoding="utf-8")
            outside_dir = td_path / "outside_dir"
            outside_dir.mkdir(parents=True, exist_ok=True)
            (outside_dir / "escaped.ipd.md").write_text(
                "ESCAPED DIR\n", encoding="utf-8"
            )

            # Valid companion targets (exact + glob)
            valid_exact = (
                records_root
                / "plans"
                / "executed"
                / "20261121-cmpset-01-val111-exact.ipd.md"
            )
            valid_exact.write_text("# Valid exact target\n", encoding="utf-8")
            valid_glob = (
                records_root
                / "plans"
                / "executed"
                / "20261121-cmpset-02-val222-glob.ipd.md"
            )
            valid_glob.write_text("# Valid glob target\n", encoding="utf-8")

            # Symlinks inside records_root pointing outside records_root
            sym_file = (
                records_root
                / "plans"
                / "executed"
                / "20261121-cmpset-03-sym333-escape.ipd.md"
            )
            sym_file.symlink_to(outside_file)
            sym_dir = records_root / "plans" / "escape_link_dir"
            sym_dir.symlink_to(outside_dir)

            # Legacy inline `- Scope-Paths:` plan (no meta/<id6>.jsonl) mixing valid, invalid,
            # unmatched, nonexistent, traversal, and escaping-symlink targets
            legacy_plan = (
                records_root
                / "plans"
                / "pending"
                / "20261124-cmpset-04-leg444-legacy.ipd.md"
            )
            legacy_scope = ", ".join(
                [
                    "app.py",
                    ".aw/records/../../outside_secret.md",
                    ".aw/records/plans/../../outside_secret.md",
                    ".aw/records/plans/**/does-not-match-*.ipd.md",
                    ".aw/records/plans/pending/nonexistent-literal.ipd.md",
                    f".aw/records/plans/executed/{sym_file.name}",
                    ".aw/records/plans/escape_link_dir/escaped.ipd.md",
                    ".aw/records/plans/escape_link_dir/**",
                    f".aw/records/plans/executed/{valid_exact.name}",
                    ".aw/records/plans/**/20261121-cmpset-*-val222-*.ipd.md",
                    ".aw/records/plans/**/*.ipd.md",
                ]
            )
            legacy_plan.write_text(
                (
                    "# IPD: Legacy inline scope paths\n\n"
                    "- Id: leg444\n"
                    "- Status: approved\n"
                    f"- Scope-Paths: {legacy_scope}\n\n"
                    "## Goal\n\nTest legacy inline staging.\n"
                ),
                encoding="utf-8",
            )

            with _patched_env(env):
                wt, _handle = _add_lane_worktree(target, "leg444", env)
                staged_plan = lane_containment.resolve_companion_lane_path(
                    wt, legacy_plan, repo=target, overwrite=False
                )
                assert staged_plan is not None

                staged_tuple = lane_containment.stage_companion_scope_paths(
                    wt, staged_plan, repo=target, plan_id="leg444"
                )
                staged_rels = [p.relative_to(wt).as_posix() for p in staged_tuple]

                # Valid sibling entries staged despite invalid traversal/symlink entries
                self.assertIn(
                    f".aw/records/plans/executed/{valid_exact.name}", staged_rels
                )
                self.assertIn(
                    f".aw/records/plans/executed/{valid_glob.name}", staged_rels
                )
                # Deterministic sorted order
                self.assertEqual(staged_rels, sorted(staged_rels))
                # Escaping symlinks and traversal targets never entered the lane
                self.assertFalse(
                    (
                        wt / ".aw" / "records" / "plans" / "executed" / sym_file.name
                    ).exists()
                )
                self.assertFalse(
                    (wt / ".aw" / "records" / "plans" / "escape_link_dir").exists()
                )
                for p in staged_tuple:
                    self.assertFalse(p.is_symlink())
                    content = p.read_text(encoding="utf-8")
                    self.assertNotIn("TOP SECRET", content)
                    self.assertNotIn("ESCAPED DIR", content)

                # Retry preservation (overwrite=False): preserves edits, never resurrects or returns deletions
                staged_exact = (
                    wt / ".aw" / "records" / "plans" / "executed" / valid_exact.name
                )
                staged_glob = (
                    wt / ".aw" / "records" / "plans" / "executed" / valid_glob.name
                )
                staged_exact.write_text(
                    "# Edited in lane attempt 1\n", encoding="utf-8"
                )
                staged_glob.unlink()

                retry_tuple = lane_containment.stage_companion_scope_paths(
                    wt, staged_plan, repo=target, plan_id="leg444"
                )
                retry_rels = [p.relative_to(wt).as_posix() for p in retry_tuple]
                self.assertEqual(
                    staged_exact.read_text(encoding="utf-8"),
                    "# Edited in lane attempt 1\n",
                )
                self.assertIn(
                    f".aw/records/plans/executed/{valid_exact.name}", retry_rels
                )
                self.assertFalse(staged_glob.exists())
                self.assertNotIn(
                    f".aw/records/plans/executed/{valid_glob.name}", retry_rels
                )

                # Placeholder / grandfathered Scope-Paths return empty tuple
                self.assertEqual(
                    lane_containment.stage_companion_scope_paths(
                        wt,
                        staged_plan,
                        repo=target,
                        scope_paths=["TODO (declare scope paths)"],
                    ),
                    (),
                )
                self.assertEqual(
                    lane_containment.stage_companion_scope_paths(
                        wt,
                        staged_plan,
                        repo=target,
                        scope_paths=["grandfathered"],
                    ),
                    (),
                )

                # Lane-side containment ValueError from resolve_companion_lane_path fails closed
                wt_sym, _ = _add_lane_worktree(target, "sym999", env)
                (wt_sym / ".aw").mkdir(parents=True, exist_ok=True)
                (wt_sym / ".aw" / "records").symlink_to(records_root)
                with self.assertRaises(ValueError):
                    lane_containment.stage_companion_scope_paths(
                        wt_sym,
                        legacy_plan,
                        repo=target,
                        scope_paths=[f".aw/records/plans/executed/{valid_exact.name}"],
                    )

                # Non-external (`repository`) backend returns () without mutating lane
                plain_repo = td_path / "plain_repo"
                init_repo(plain_repo)
                (plain_repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
                (plain_repo / ".aw" / "config" / "project.json").write_text(
                    json.dumps(
                        {
                            "schema_version": 2,
                            "metadata_schema": 2,
                            "delivery_mode": "tracked",
                            "records_backend": "repository",
                        }
                    )
                    + "\n",
                    encoding="utf-8",
                )
                (plain_repo / ".aw" / "records" / "plans" / "pending").mkdir(
                    parents=True, exist_ok=True
                )
                plain_plan = (
                    plain_repo
                    / ".aw"
                    / "records"
                    / "plans"
                    / "pending"
                    / "20261124-pln-01-pln001-plain.ipd.md"
                )
                plain_plan.write_text("# Plain repo plan\n", encoding="utf-8")
                self.assertEqual(
                    lane_containment.stage_companion_scope_paths(
                        plain_repo,
                        plain_plan,
                        repo=plain_repo,
                        scope_paths=[
                            ".aw/records/plans/pending/20261124-pln-01-pln001-plain.ipd.md"
                        ],
                    ),
                    (),
                )


if __name__ == "__main__":
    unittest.main()

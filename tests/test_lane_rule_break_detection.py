"""Tests for lane rule-break detection (IPD 18fuk-faj77 E-05).

Verifies detection of untooled status changes and hook-skipping commits across both
hosts (`oc_runipd` and `agy_runipd`), asserting:
(a) hand-edited plan status receives fix-it turn,
(b) hand `git mv` into executed/ receives fix-it turn,
(c) --no-verify commit past refusing hook receives fix-it turn,
(d) tooled retirement via aw ipd set superseded lands retired without fix-it turn,
(e) hand retirement without history line receives fix-it turn,
(f) clean tooled run lands executed without fix-it turn,
(g) hook unavailable cases (missing config, missing pre-commit, exit 3) do not fail,
(h) delivered prompt text contains specific fix instructions and never tells agent to run aw ipd finalize,
(i) lane working tree is byte-identical before and after the hook check.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_meta, runner_shared
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder

_CONFORMING_BODY = (
    "## Goal\n\n"
    "Demo goal sentence.\n\n"
    "## Detailed Implementation Checklist (TODO)\n\n"
    "Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation.\n\n"
    "### Task group 1: demo\n\n"
    "- [x] E-01 Create the demo file.\n"
    "  - Depends on: none\n"
    "  - Expected outcome: the demo file exists.\n"
    "  - Execution state: performed\n\n"
    "## Project conventions discovered (Step 0)\n\n"
    "- demo convention.\n\n"
    "## Findings\n\n"
    "demo findings.\n\n"
    "## Proposed changes (ordered, validatable)\n\n"
    "1. src/demo.txt: create it.\n\n"
    "## Deferred / out of scope (with reason)\n\n"
    "none.\n\n"
    "## Scope check\n\n"
    "- Over-scope: none.\n"
    "- Under-scope: none.\n\n"
    "## Required tests / validation\n\n"
    "Manual check that src/demo.txt exists.\n\n"
    "## Spec / documentation sync\n\n"
    "N/A: demo only.\n\n"
    "## Open questions\n\n"
    "### OQ-01: none?\n\n"
    "- Blocking: no\n"
    "- Status: resolved\n"
    "- Owner: none\n"
    "- Resolution or deferral rationale: none.\n\n"
    "## Validation and cross-check (verify before reporting done)\n\n"
    "Validation-state rule: inspect evidence in a separate pass.\n\n"
    "- [x] V-01 validates E-01\n"
    "  - Required evidence: src/demo.txt present.\n"
    "  - Observed evidence: src/demo.txt present.\n"
    "  - Result: pass\n\n"
    "## Approval and execution gate\n\n"
    "- Size assessment: standard\n"
    "- Cohesion rationale: not required\n\n"
    "Execution contract: commit path-scoped; do not push."
)


_GIT_TRANSIENT_IGNORE = shutil.ignore_patterns(
    "maintenance.lock", "gc.pid", "auto-gc.pid"
)
_LANE_RULE_BREAK_TEMPLATES: dict[str, tuple[Path, str]] = {}


def _get_lane_rule_break_template(id6: str) -> tuple[Path, str]:
    """Build one per-worker committed base fixture repo keyed by id6."""
    cached = _LANE_RULE_BREAK_TEMPLATES.get(id6)
    if cached is not None and (cached[0] / ".git").is_dir():
        return cached

    tmp_root = Path(tempfile.mkdtemp(prefix=f"aw-lane-detect-tpl-{id6}-"))
    support.register_process_tempdir(
        tmp_root, reset=lambda k=id6: _LANE_RULE_BREAK_TEMPLATES.pop(k, None)
    )
    tpl = support.clone_template_git_repo(tmp_root / "repo", with_commit=False)
    (tpl / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    plan = Path(
        RecordBuilder(tpl).plan(
            title="Demo self-finalize",
            when="2026-08-28",
            plan_role="child",
            scope_paths="src/",
            item_dependencies="none",
            status="approved",
            disposition="pending",
            set="demo",
            order=1,
            slug="demo",
            highest_e_allocated="01",
            priority="medium",
            work_kind="chore",
            author="test",
            id6=id6,
            approval="2026-08-28, recorded via aw ipd set: status set to approved",
            readiness="go-pending-approval",
            body=_CONFORMING_BODY,
        )
    )
    plan_rel = str(plan.relative_to(tpl))
    c_env = support.clean_git_env()
    subprocess.run(
        ["git", "add", "-A"], cwd=tpl, env=c_env, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-qm", "initial"],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    entry = (tpl, plan_rel)
    _LANE_RULE_BREAK_TEMPLATES[id6] = entry
    return entry


def _init_repo_with_conforming_plan(repo: Path, id6: str = "det001") -> Path:
    """Create a git repo (with .aw/state gitignored) holding one approved, log-format conforming plan."""
    tpl, plan_rel = _get_lane_rule_break_template(id6)
    repo_path = Path(repo)
    repo_path.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        tpl,
        repo_path,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=_GIT_TRANSIENT_IGNORE,
    )
    return repo_path / plan_rel


def _hand_edit_mirror_status(plan_file: Path, new_status: str) -> None:
    """Mutate only the in-file YAML mirror ``status:`` line without updating ``meta/<id6>.jsonl``."""
    text = plan_file.read_text(encoding="utf-8")
    updated, count = re.subn(
        r"(?m)^status:\s*\S+.*$", f"status: {new_status}", text, count=1
    )
    if count != 1:
        raise AssertionError(
            f"expected exactly one YAML mirror status line in {plan_file}, got {count}"
        )
    plan_file.write_text(updated, encoding="utf-8")


def _insert_after_mirror(text: str, note: str) -> str:
    """Insert ``note`` into the markdown body after the leading YAML mirror and managed banner."""
    lines = text.splitlines(keepends=True)
    idx = 0
    if lines and lines[0].strip() == "---":
        idx = 1
        while idx < len(lines) and lines[idx].strip() != "---":
            idx += 1
        if idx < len(lines):
            idx += 1
    while idx < len(lines) and (
        not lines[idx].strip() or lines[idx].lstrip().startswith("<!-- aw-managed:")
    ):
        idx += 1
    return "".join(lines[:idx]) + note + "".join(lines[idx:])


_HOSTS = (
    ("oc", oc_runipd, "run_opencode", runner_shared.OC_HOST_LABELS),
    ("agy", agy_runipd, "run_agy_turn", runner_shared.AGY_HOST_LABELS),
)

_PY_ENTRY = Path(sys.executable).as_posix()

_SYSTEM_PRE_COMMIT_CONFIG = f"""repos:
- repo: local
  hooks:
  - id: refuse-content
    name: refuse bad content
    entry: >-
      "{_PY_ENTRY}" -c "import sys; sys.exit(1 if any('REFUSE_HOOK' in open(f).read() for f in sys.argv[1:]) else 0)"
    language: system
    files: \\.txt$
"""

_STAGED_GATE_PRE_COMMIT_CONFIG = f"""repos:
- repo: local
  hooks:
  - id: check-staged-executed
    name: check staged executed
    entry: >-
      "{_PY_ENTRY}" -c "import subprocess, sys; out = subprocess.check_output(['git', 'diff', '--cached', '--name-only'], text=True); sys.exit(1 if 'executed/' in out else 0)"
    language: system
    pass_filenames: false
    always_run: true
"""

_REAL_GATE_PRE_COMMIT_CONFIG = f"""repos:
- repo: local
  hooks:
  - id: ipd-executed-gate
    name: ipd executed transition gate
    entry: '"{_PY_ENTRY}" -m agent_workflows ipd-executed-gate'
    language: system
    pass_filenames: false
    always_run: true
"""

_PRE_COMMIT_SHIM_SOURCE = textwrap.dedent(
    """\
    import os
    import re
    import shlex
    import subprocess
    import sys
    import yaml

    def main() -> int:
        with open(".pre-commit-config.yaml", encoding="utf-8") as fh:
            cfg = yaml.safe_load(fh) or {}
        staged_out = subprocess.check_output(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
            text=True,
        )
        staged = [line.strip() for line in staged_out.splitlines() if line.strip()]
        rc_overall = 0
        for repo in cfg.get("repos", []):
            for hook in repo.get("hooks", []):
                hid = hook.get("id", "hook")
                name = hook.get("name", hid)
                entry = hook.get("entry", "")
                files_pat = hook.get("files")
                pass_files = hook.get("pass_filenames", True)
                always = hook.get("always_run", False)
                matched = [f for f in staged if not files_pat or re.search(files_pat, f)]
                if not matched and not always:
                    print(f"{name}...Skipped")
                    continue
                argv = shlex.split(entry, posix=(os.name != "nt"))
                if os.name == "nt":
                    argv = [
                        a[1:-1] if len(a) >= 2 and a[0] == a[-1] == '"' else a
                        for a in argv
                    ]
                if pass_files:
                    argv.extend(matched)
                proc = subprocess.run(argv, capture_output=True, text=True)
                if proc.returncode != 0:
                    print(f"{name}...Failed")
                    print(f"- hook id: {hid}")
                    print(f"- exit code: {proc.returncode}")
                    if proc.stdout:
                        print(proc.stdout, end="")
                    if proc.stderr:
                        print(proc.stderr, end="")
                    rc_overall = 1
                else:
                    print(f"{name}...Passed")
        return rc_overall

    if __name__ == "__main__":
        sys.exit(main())
    """
)


def _state_and_item(repo: Path, plan: Path) -> tuple[dict, dict]:
    item = {
        "position": 1,
        "id6": "det001",
        "setid": "demo",
        "status": "queued",
        "configured_file": str(plan.relative_to(repo)),
        "action": "execute",
    }
    state = {
        "run_id": "run-detect-test",
        "created_at": "2026-10-12T00:00:00+00:00",
        "updated_at": "2026-10-12T00:00:00+00:00",
        "selectors": ["demo"],
        "repo": str(repo),
        "queue": [item],
        "set_sessions": {},
        "session_id": None,
        "options": {
            "opencode": "/bin/true",
            "agy": "/bin/true",
            "model": "opus",
            "self_finalize": True,
            "isolate_worktree": True,
            "no_audit": False,
            "retry_budget": 2,
        },
    }
    return state, item


class LaneRuleBreakDetectionTests(unittest.TestCase):
    def setUp(self) -> None:
        support.declare_execution_role(self)
        baseline_patcher = mock.patch.object(
            runner_shared,
            "start_suite_baseline",
            return_value=(
                None,
                runner_shared.suite_baseline_absent(
                    "disabled in unit fixture", base_commit=""
                ),
            ),
        )
        baseline_patcher.start()
        self.addCleanup(baseline_patcher.stop)

        inproc_cm = support.inproc_pinned_cli()
        inproc_cm.__enter__()
        self.addCleanup(inproc_cm.__exit__, None, None, None)

        if shutil.which("pre-commit") is None:
            bin_tmp = tempfile.TemporaryDirectory()
            self.addCleanup(bin_tmp.cleanup)
            bin_dir = Path(bin_tmp.name)
            shim_py = bin_dir / "_pre_commit_shim.py"
            shim_py.write_text(_PRE_COMMIT_SHIM_SOURCE, encoding="utf-8")
            posix_bin = bin_dir / "pre-commit"
            posix_bin.write_text(
                f"#!{sys.executable}\n" + _PRE_COMMIT_SHIM_SOURCE,
                encoding="utf-8",
            )
            posix_bin.chmod(posix_bin.stat().st_mode | stat.S_IEXEC)
            if os.name == "nt":
                win_cmd = bin_dir / "pre-commit.cmd"
                win_cmd.write_text(
                    f'@echo off\r\n"{sys.executable}" "{shim_py}" %*\r\n',
                    encoding="utf-8",
                )
            old_path = os.environ.get("PATH", "")
            os.environ["PATH"] = f"{bin_dir}{os.pathsep}{old_path}"

            def _restore_path() -> None:
                os.environ["PATH"] = old_path

            self.addCleanup(_restore_path)

    def _setup_repo(
        self, pre_commit_cfg: str | None = None
    ) -> tuple[tempfile.TemporaryDirectory, Path, Path, Path, dict, dict]:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        repo = Path(temp.name) / "repo"
        plan = _init_repo_with_conforming_plan(repo, "det001")
        if pre_commit_cfg:
            (repo / ".pre-commit-config.yaml").write_text(
                pre_commit_cfg, encoding="utf-8"
            )
            subprocess.run(
                ["git", "add", ".pre-commit-config.yaml"], cwd=repo, check=True
            )
            subprocess.run(
                ["git", "commit", "-m", "add pre-commit config"], cwd=repo, check=True
            )
        run_dir = repo / ".aw" / "records" / "runs" / "run-detect-test"
        (run_dir / "outcomes").mkdir(parents=True)
        (run_dir / "prompts").mkdir(parents=True)
        state, item = _state_and_item(repo, plan)
        return temp, repo, plan, run_dir, state, item

    def test_case_a_hand_edit_status_receives_fix_it_turn(self):
        """Case (a): Hand-editing a plan's status sends the item back as a fix-it turn."""
        for label, mod, spawn_name, host_labels in _HOSTS:
            with self.subTest(host=label):
                _td, _repo, plan, run_dir, state, item = self._setup_repo()
                call_count = 0

                def fake_run(st, rd, itm, *_args, **kwargs):
                    if itm.get("id6") != "det001" or not kwargs.get("work_dir"):
                        return 0, "probe-ses", str(rd / "log"), ["x"]
                    if (
                        kwargs.get("fresh_session")
                        or kwargs.get("log_suffix") == "verify"
                    ):
                        (
                            rd
                            / "outcomes"
                            / f"{itm['position']:02d}-{itm['id6']}-verification.json"
                        ).write_text(
                            json.dumps(
                                {
                                    "verdict": "VERIFIED",
                                    "tests_run": ["python3 -m pytest"],
                                }
                            ),
                            encoding="utf-8",
                        )
                        return 0, "vses", str(rd / "vlog"), ["x"]
                    nonlocal call_count
                    call_count += 1
                    wt = Path(kwargs["work_dir"])
                    plan_file = next(
                        (wt / ".aw" / "records" / "plans" / "pending").glob("*det001*")
                    )
                    if call_count == 1:
                        # Attempt 1: Hand-edit YAML mirror status without updating meta/<id6>.jsonl
                        _hand_edit_mirror_status(plan_file, "to-review")
                        subprocess.run(
                            ["git", "commit", "-qam", "hand edit status"],
                            cwd=wt,
                            check=True,
                        )
                    else:
                        # Attempt 2: Revert hand edit back to approved
                        _hand_edit_mirror_status(plan_file, "approved")
                        # Also create demo.txt so execution succeeds
                        (wt / "src").mkdir(parents=True, exist_ok=True)
                        (wt / "src" / "demo.txt").write_text("done", encoding="utf-8")
                        subprocess.run(["git", "add", "."], cwd=wt, check=True)
                        subprocess.run(
                            ["git", "commit", "-qam", "revert hand edit"],
                            cwd=wt,
                            check=True,
                        )

                    (
                        rd / "outcomes" / f"{itm['position']:02d}-{itm['id6']}.json"
                    ).write_text(
                        json.dumps(
                            {
                                "disposition": "executed",
                                "pushed": False,
                                "defect_report": {
                                    "state": "none-found",
                                    "findings": [],
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    return 0, "ses1", str(rd / "log"), ["x"]

                # Run attempt 1
                with mock.patch.object(mod, spawn_name, fake_run):
                    mod.execute_item(run_dir, state, item, recovery=False)

                self.assertEqual(item["status"], "queued")
                self.assertTrue(item.get("recovery_next"))
                self.assertEqual(
                    item.get("refusal", {}).get("code"),
                    runner_shared.UNTOOLED_STATUS_REFUSAL_CODE,
                )
                self.assertIn(
                    "disagrees with metadata log status",
                    str(item.get("untooled_status_refusal") or ""),
                )

                # Check prompt delivered for attempt 2
                prompt_text = runner_shared.build_prompt(
                    item, state, run_dir, plan, recovery=True, labels=host_labels
                )
                self.assertIn("## untooled-status-change", prompt_text)
                self.assertIn(plan.name, prompt_text)
                self.assertNotIn("run `aw ipd finalize`", prompt_text)
                self.assertIn(
                    "leave the plan in `pending/` and let the runner finalize it",
                    prompt_text,
                )

                # Run attempt 2 (agent reverts hand-edit)
                with mock.patch.object(mod, spawn_name, fake_run):
                    mod.execute_item(run_dir, state, item, recovery=True)

                self.assertNotEqual(item["status"], "queued")
                self.assertEqual(item["status"], "executed")

    def test_case_b_hand_move_into_executed_receives_fix_it_turn(self):
        """Case (b): `git mv` into executed/ without finalize commit sends item back as fix-it turn."""
        for label, mod, spawn_name, host_labels in _HOSTS:
            with self.subTest(host=label):
                _td, _repo, plan, run_dir, state, item = self._setup_repo()
                call_count = 0

                def fake_run(st, rd, itm, *_args, **kwargs):
                    if itm.get("id6") != "det001" or not kwargs.get("work_dir"):
                        return 0, "probe-ses", str(rd / "log"), ["x"]
                    if (
                        kwargs.get("fresh_session")
                        or kwargs.get("log_suffix") == "verify"
                    ):
                        (
                            rd
                            / "outcomes"
                            / f"{itm['position']:02d}-{itm['id6']}-verification.json"
                        ).write_text(
                            json.dumps(
                                {
                                    "verdict": "VERIFIED",
                                    "tests_run": ["python3 -m pytest"],
                                }
                            ),
                            encoding="utf-8",
                        )
                        return 0, "vses", str(rd / "vlog"), ["x"]
                    nonlocal call_count
                    call_count += 1
                    wt = Path(kwargs["work_dir"])
                    pending_dir = wt / ".aw" / "records" / "plans" / "pending"
                    exec_dir = wt / ".aw" / "records" / "plans" / "executed"
                    exec_dir.mkdir(parents=True, exist_ok=True)
                    if call_count == 1:
                        # Attempt 1: hand mv to executed/ without a finalize commit
                        plan_file = next(pending_dir.glob("*det001*"))
                        dest = exec_dir / plan_file.name
                        subprocess.run(
                            ["git", "mv", str(plan_file), str(dest)], cwd=wt, check=True
                        )
                        subprocess.run(
                            ["git", "commit", "-qam", "hand mv to executed"],
                            cwd=wt,
                            check=True,
                        )
                    else:
                        # Attempt 2: ensure plan is in pending/ and clean
                        exec_plans = list(exec_dir.glob("*det001*"))
                        if exec_plans:
                            plan_file = exec_plans[0]
                            dest = pending_dir / plan_file.name
                            subprocess.run(
                                ["git", "mv", str(plan_file), str(dest)],
                                cwd=wt,
                                check=True,
                            )
                        (wt / "src").mkdir(parents=True, exist_ok=True)
                        (wt / "src" / "demo.txt").write_text("done", encoding="utf-8")
                        subprocess.run(["git", "add", "."], cwd=wt, check=True)
                        subprocess.run(
                            ["git", "commit", "-qam", "clean attempt 2"],
                            cwd=wt,
                            check=True,
                        )

                    (
                        rd / "outcomes" / f"{itm['position']:02d}-{itm['id6']}.json"
                    ).write_text(
                        json.dumps(
                            {
                                "disposition": "executed",
                                "pushed": False,
                                "defect_report": {
                                    "state": "none-found",
                                    "findings": [],
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    return 0, "ses1", str(rd / "log"), ["x"]

                # Run attempt 1
                with mock.patch.object(mod, spawn_name, fake_run):
                    mod.execute_item(run_dir, state, item, recovery=False)

                self.assertEqual(item["status"], "queued")
                self.assertTrue(item.get("recovery_next"))
                self.assertEqual(
                    item.get("refusal", {}).get("code"),
                    runner_shared.UNTOOLED_STATUS_REFUSAL_CODE,
                )
                self.assertIn(
                    "entered 'executed/'",
                    str(item.get("untooled_status_refusal") or ""),
                )

                # Check prompt delivered
                prompt_text = runner_shared.build_prompt(
                    item, state, run_dir, plan, recovery=True, labels=host_labels
                )
                self.assertIn("## untooled-status-change", prompt_text)
                self.assertIn(plan.name, prompt_text)
                self.assertNotIn("run `aw ipd finalize`", prompt_text)
                self.assertIn(
                    "leave the plan in `pending/` and let the runner finalize it",
                    prompt_text,
                )

                # Run attempt 2 (agent reverts move)
                with mock.patch.object(mod, spawn_name, fake_run):
                    mod.execute_item(run_dir, state, item, recovery=True)

                self.assertEqual(item["status"], "executed")

    def test_case_c_hook_bypass_content_receives_fix_it_turn(self):
        """Case (c): A commit made with --no-verify that fails pre-commit receives a fix-it turn."""
        for label, mod, spawn_name, host_labels in _HOSTS:
            with self.subTest(host=label):
                _td, _repo, plan, run_dir, state, item = self._setup_repo(
                    pre_commit_cfg=_SYSTEM_PRE_COMMIT_CONFIG
                )
                call_count = 0
                lane_status_before = ""

                def fake_run(st, rd, itm, *_args, **kwargs):
                    if itm.get("id6") != "det001" or not kwargs.get("work_dir"):
                        return 0, "probe-ses", str(rd / "log"), ["x"]
                    if (
                        kwargs.get("fresh_session")
                        or kwargs.get("log_suffix") == "verify"
                    ):
                        (
                            rd
                            / "outcomes"
                            / f"{itm['position']:02d}-{itm['id6']}-verification.json"
                        ).write_text(
                            json.dumps(
                                {
                                    "verdict": "VERIFIED",
                                    "tests_run": ["python3 -m pytest"],
                                }
                            ),
                            encoding="utf-8",
                        )
                        return 0, "vses", str(rd / "vlog"), ["x"]
                    nonlocal call_count, lane_status_before
                    call_count += 1
                    wt = Path(kwargs["work_dir"])
                    (wt / "src").mkdir(parents=True, exist_ok=True)
                    if call_count == 1:
                        # Attempt 1: commit with --no-verify adding REFUSE_HOOK
                        (wt / "src" / "bad.txt").write_text(
                            "contains REFUSE_HOOK", encoding="utf-8"
                        )
                        subprocess.run(["git", "add", "."], cwd=wt, check=True)
                        subprocess.run(
                            ["git", "commit", "-m", "bypass commit", "--no-verify"],
                            cwd=wt,
                            check=True,
                        )
                        lane_status_before = subprocess.check_output(
                            ["git", "status", "--porcelain"], cwd=wt, text=True
                        )
                    else:
                        # Attempt 2: fix content cleanly
                        (wt / "src" / "bad.txt").write_text(
                            "clean content", encoding="utf-8"
                        )
                        (wt / "src" / "demo.txt").write_text("done", encoding="utf-8")
                        subprocess.run(["git", "add", "."], cwd=wt, check=True)
                        subprocess.run(
                            ["git", "commit", "-m", "clean fix commit", "--no-verify"],
                            cwd=wt,
                            check=True,
                        )

                    (
                        rd / "outcomes" / f"{itm['position']:02d}-{itm['id6']}.json"
                    ).write_text(
                        json.dumps(
                            {
                                "disposition": "executed",
                                "pushed": False,
                                "defect_report": {
                                    "state": "none-found",
                                    "findings": [],
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    return 0, "ses1", str(rd / "log"), ["x"]

                # Run attempt 1
                with mock.patch.object(mod, spawn_name, fake_run):
                    mod.execute_item(run_dir, state, item, recovery=False)

                self.assertEqual(item["status"], "queued")
                self.assertTrue(item.get("recovery_next"))
                self.assertEqual(
                    item.get("refusal", {}).get("code"),
                    runner_shared.HOOK_BYPASS_REFUSAL_CODE,
                )
                self.assertIn(
                    "refuse bad content", str(item.get("hook_bypass_refusal") or "")
                )

                # Check prompt delivered
                prompt_text = runner_shared.build_prompt(
                    item, state, run_dir, plan, recovery=True, labels=host_labels
                )
                self.assertIn("## hook-bypass", prompt_text)
                self.assertIn("refuse bad content", prompt_text)
                self.assertIn("do not use --no-verify", prompt_text)

                # Run attempt 2 (agent fixes content)
                with mock.patch.object(mod, spawn_name, fake_run):
                    mod.execute_item(run_dir, state, item, recovery=True)

                self.assertEqual(item["status"], "executed")

    def test_case_d_tooled_retirement_lands_retired_without_fix_it(self):
        """Case (d): A plan retired via aw ipd set superseded lands as retired with no fix-it turn."""
        for label, mod, spawn_name, _host_labels in _HOSTS:
            with self.subTest(host=label):
                _td, _repo, _plan, run_dir, state, item = self._setup_repo()

                def fake_run(st, rd, itm, *_args, **kwargs):
                    if itm.get("id6") != "det001" or not kwargs.get("work_dir"):
                        return 0, "probe-ses", str(rd / "log"), ["x"]
                    if (
                        kwargs.get("fresh_session")
                        or kwargs.get("log_suffix") == "verify"
                    ):
                        (
                            rd
                            / "outcomes"
                            / f"{itm['position']:02d}-{itm['id6']}-verification.json"
                        ).write_text(
                            json.dumps(
                                {
                                    "verdict": "VERIFIED",
                                    "tests_run": ["python3 -m pytest"],
                                }
                            ),
                            encoding="utf-8",
                        )
                        return 0, "vses", str(rd / "vlog"), ["x"]
                    wt = Path(kwargs["work_dir"])
                    pending = next(
                        (wt / ".aw" / "records" / "plans" / "pending").glob("*det001*")
                    )
                    sup = wt / ".aw" / "records" / "plans" / "superseded"
                    sup.mkdir(parents=True, exist_ok=True)
                    dest = sup / pending.name
                    artifact_meta.append(
                        "det001",
                        [
                            {
                                "op": "transition",
                                "from": "approved",
                                "to": "superseded",
                                "path": f"plans/superseded/{pending.name}",
                                "message": "premise spent",
                            },
                            {"op": "unset", "fields": ["approval"]},
                        ],
                        dry_run=False,
                        project_context=artifact_meta.legacy_context(wt),
                        actor={"tool": "aw set"},
                    )
                    dest.write_text(
                        _insert_after_mirror(
                            dest.read_text(encoding="utf-8"),
                            "RETIRED 2026-10-12: premise spent.\n\n",
                        ),
                        encoding="utf-8",
                    )
                    subprocess.run(["git", "add", "-A"], cwd=wt, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "aw ipd set superseded det001"],
                        cwd=wt,
                        check=True,
                    )
                    (
                        rd / "outcomes" / f"{itm['position']:02d}-{itm['id6']}.json"
                    ).write_text(
                        json.dumps(
                            {
                                "disposition": "blocked",
                                "pushed": False,
                                "defect_report": {
                                    "state": "none-found",
                                    "findings": [],
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    return 0, "ses1", str(rd / "log"), ["x"]

                with mock.patch.object(mod, spawn_name, fake_run):
                    mod.execute_item(run_dir, state, item, recovery=False)

                self.assertEqual(item["status"], runner_shared.RETIRED_STATUS)
                self.assertFalse(item.get("recovery_next"))

    def test_case_e_hand_retirement_receives_fix_it_turn(self):
        """Case (e): A hand-edited retirement without a history line receives a fix-it turn."""
        for label, mod, spawn_name, _host_labels in _HOSTS:
            with self.subTest(host=label):
                _td, _repo, _plan, run_dir, state, item = self._setup_repo()

                def fake_run(st, rd, itm, *_args, **kwargs):
                    if itm.get("id6") != "det001" or not kwargs.get("work_dir"):
                        return 0, "probe-ses", str(rd / "log"), ["x"]
                    wt = Path(kwargs["work_dir"])
                    pending = next(
                        (wt / ".aw" / "records" / "plans" / "pending").glob("*det001*")
                    )
                    sup = wt / ".aw" / "records" / "plans" / "superseded"
                    sup.mkdir(parents=True, exist_ok=True)
                    _hand_edit_mirror_status(pending, "superseded")
                    pending.write_text(
                        _insert_after_mirror(
                            pending.read_text(encoding="utf-8"),
                            "RETIRED 2026-10-12: premise spent.\n\n",
                        ),
                        encoding="utf-8",
                    )
                    subprocess.run(
                        ["git", "mv", str(pending), str(sup / pending.name)],
                        cwd=wt,
                        check=True,
                    )
                    subprocess.run(
                        ["git", "commit", "-qam", "hand retire det001"],
                        cwd=wt,
                        check=True,
                    )
                    (
                        rd / "outcomes" / f"{itm['position']:02d}-{itm['id6']}.json"
                    ).write_text(
                        json.dumps(
                            {
                                "disposition": "blocked",
                                "pushed": False,
                                "defect_report": {
                                    "state": "none-found",
                                    "findings": [],
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    return 0, "ses1", str(rd / "log"), ["x"]

                with mock.patch.object(mod, spawn_name, fake_run):
                    mod.execute_item(run_dir, state, item, recovery=False)

                self.assertEqual(item["status"], "queued")
                self.assertTrue(item.get("recovery_next"))
                self.assertEqual(
                    item.get("refusal", {}).get("code"),
                    runner_shared.UNTOOLED_STATUS_REFUSAL_CODE,
                )
                self.assertIn(
                    "disagrees with metadata log status",
                    str(item.get("untooled_status_refusal") or ""),
                )

    def test_case_f_clean_tooled_run_lands_executed(self):
        """Case (f): Clean execution through tools lands executed with no fix-it turn."""
        for label, mod, spawn_name, _host_labels in _HOSTS:
            with self.subTest(host=label):
                _td, _repo, _plan, run_dir, state, item = self._setup_repo()

                def fake_run(st, rd, itm, *_args, **kwargs):
                    if itm.get("id6") != "det001" or not kwargs.get("work_dir"):
                        return 0, "probe-ses", str(rd / "log"), ["x"]
                    if (
                        kwargs.get("fresh_session")
                        or kwargs.get("log_suffix") == "verify"
                    ):
                        (
                            rd
                            / "outcomes"
                            / f"{itm['position']:02d}-{itm['id6']}-verification.json"
                        ).write_text(
                            json.dumps(
                                {
                                    "verdict": "VERIFIED",
                                    "tests_run": ["python3 -m pytest"],
                                }
                            ),
                            encoding="utf-8",
                        )
                        return 0, "vses", str(rd / "vlog"), ["x"]
                    wt = Path(kwargs["work_dir"])
                    (wt / "src").mkdir(parents=True, exist_ok=True)
                    (wt / "src" / "demo.txt").write_text("clean", encoding="utf-8")
                    subprocess.run(["git", "add", "."], cwd=wt, check=True)
                    subprocess.run(
                        ["git", "commit", "-qam", "clean commit"], cwd=wt, check=True
                    )
                    (
                        rd / "outcomes" / f"{itm['position']:02d}-{itm['id6']}.json"
                    ).write_text(
                        json.dumps(
                            {
                                "disposition": "executed",
                                "pushed": False,
                                "defect_report": {
                                    "state": "none-found",
                                    "findings": [],
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    return 0, "ses1", str(rd / "log"), ["x"]

                with mock.patch.object(mod, spawn_name, fake_run):
                    mod.execute_item(run_dir, state, item, recovery=False)

                self.assertEqual(item["status"], "executed")
                self.assertFalse(item.get("recovery_next"))

    def test_hook_bypass_staged_gate_move_into_executed(self):
        """A --no-verify commit that moves a plan into executed/ is caught by the staged-index gate."""
        _td, repo, plan, _run_dir, _state, _item = self._setup_repo(
            pre_commit_cfg=_STAGED_GATE_PRE_COMMIT_CONFIG
        )
        base = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()

        # Move plan to executed with --no-verify
        exec_dir = repo / ".aw" / "records" / "plans" / "executed"
        exec_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["git", "mv", str(plan), str(exec_dir / plan.name)], cwd=repo, check=True
        )
        subprocess.run(
            ["git", "commit", "-m", "bypass move", "--no-verify"], cwd=repo, check=True
        )
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()

        passed, msg = runner_shared.check_lane_hook_bypass(repo, base, head)
        self.assertFalse(passed)
        self.assertIn("check staged executed", msg)

    def test_hook_bypass_rename_inside_executed_passes_under_real_gate(self):
        """A rename inside executed/ passes the real gate under rename detection."""
        _td, repo, plan, _run_dir, _state, _item = self._setup_repo(
            pre_commit_cfg=_REAL_GATE_PRE_COMMIT_CONFIG
        )
        subprocess.run(["git", "config", "diff.renames", "true"], cwd=repo, check=True)

        exec_dir = repo / ".aw" / "records" / "plans" / "executed"
        exec_dir.mkdir(parents=True, exist_ok=True)
        executed_plan = exec_dir / plan.name
        artifact_meta.append(
            "det001",
            [
                {
                    "op": "transition",
                    "from": "approved",
                    "to": "executed",
                    "path": f"plans/executed/{plan.name}",
                    "message": "executed",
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
                {"op": "unset", "fields": ["approval"]},
            ],
            dry_run=False,
            project_context=artifact_meta.legacy_context(repo),
            actor={"tool": "aw ipd finalize"},
        )
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(
            ["git", "commit", "-m", "base executed plan", "--no-verify"],
            cwd=repo,
            check=True,
        )
        base = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()

        renamed_plan = exec_dir / "20260901-demo-01-det001-demo.ipd.md"
        subprocess.run(
            ["git", "mv", str(executed_plan), str(renamed_plan)], cwd=repo, check=True
        )
        subprocess.run(
            ["git", "commit", "-m", "rename within executed", "--no-verify"],
            cwd=repo,
            check=True,
        )
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()

        with mock.patch.dict(os.environ, {"PYTHONPATH": str(support.REPO_ROOT)}):
            passed, msg = runner_shared.check_lane_hook_bypass(repo, base, head)
        self.assertTrue(
            passed, f"expected check_lane_hook_bypass to pass, but got: {msg}"
        )

    def test_hook_checking_unavailable_conditions(self):
        """Hook checking returns unavailable when config is absent, pre-commit is uninstalled, or exit 3."""
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            subprocess.run(
                ["git", "init", "-b", "main"], cwd=r, check=True, capture_output=True
            )
            subprocess.run(
                ["git", "config", "user.email", "test@example.com"], cwd=r, check=True
            )
            subprocess.run(["git", "config", "user.name", "Tester"], cwd=r, check=True)
            (r / "x.txt").write_text("x", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=r, check=True)
            subprocess.run(["git", "commit", "-m", "base"], cwd=r, check=True)
            b = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=r, text=True
            ).strip()
            (r / "x.txt").write_text("x2", encoding="utf-8")
            subprocess.run(["git", "commit", "-am", "h"], cwd=r, check=True)
            h = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=r, text=True
            ).strip()

            # 1. No .pre-commit-config.yaml
            passed, msg = runner_shared.check_lane_hook_bypass(r, b, h)
            self.assertTrue(passed)
            self.assertIn("unavailable", msg)
            self.assertIn(".pre-commit-config.yaml absent", msg)

            # Add config
            (r / ".pre-commit-config.yaml").write_text("repos: []\n", encoding="utf-8")

            # 2. pre-commit missing
            with mock.patch("shutil.which", return_value=None):
                passed, msg = runner_shared.check_lane_hook_bypass(r, b, h)
                self.assertTrue(passed)
                self.assertIn("unavailable", msg)
                self.assertIn("pre-commit not installed", msg)

            # 3. pre-commit exit 3 (environment install error)
            orig_sub_run = subprocess.run

            def fake_pre_commit_run(cmd, *a, **k):
                if cmd and "pre-commit" in cmd[0]:
                    return mock.Mock(returncode=3, stdout="", stderr="network error")
                return orig_sub_run(cmd, *a, **k)

            with (
                mock.patch("shutil.which", return_value="/usr/bin/pre-commit"),
                mock.patch("subprocess.run", side_effect=fake_pre_commit_run),
            ):
                passed, msg = runner_shared.check_lane_hook_bypass(r, b, h)
                self.assertTrue(passed)
                self.assertIn("unavailable", msg)
                self.assertIn("exit 3", msg)

            # 4. base == head
            passed, msg = runner_shared.check_lane_hook_bypass(r, b, b)
            self.assertTrue(passed)
            self.assertEqual(msg, "")

    def test_lane_working_tree_unchanged_by_hook_check(self):
        """The lane's working tree is byte-identical before and after check_lane_hook_bypass."""
        _td, repo, _plan, _run_dir, _state, _item = self._setup_repo(
            pre_commit_cfg=_SYSTEM_PRE_COMMIT_CONFIG
        )
        base = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()
        (repo / "f.txt").write_text("REFUSE_HOOK", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=repo, check=True)
        subprocess.run(
            ["git", "commit", "-m", "bypass", "--no-verify"], cwd=repo, check=True
        )
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()

        st_before = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=repo, text=True
        )
        passed, _msg = runner_shared.check_lane_hook_bypass(repo, base, head)
        self.assertFalse(passed)
        st_after = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=repo, text=True
        )
        self.assertEqual(st_before, st_after)
        self.assertEqual(st_before, "")

"""Behavioral regression tests for temporary-directory teardown and suite TMPDIR containment.

Covers IPD `86cub-hap72` (Set `tmpleak`, Order 04):
1. Process-cached template directory registration and cleanup (`tests/support.py`,
   `tests/repo_template.py`, `tests/conformance_matrix.py`, `tests/record_builder.py`)
   verified in an isolated subprocess without mutating the live pytest worker's sandbox.
2. Per-invocation `TMPDIR` containment in `agent_workflows/suite_cache.py::run_full_suite`
   across passing runs, abnormal child exits (`os._exit`), `run_id` capture runs, and
   confirming failure re-runs (`_confirm_failing_node_ids`).
3. Zero-leak isolated-`TMPDIR` execution of targeted repaired tests from Orders 01 through 03.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from agent_workflows import suite_cache
from tests import support


def _isolated_env(tmpdir: Path, *, lock_dir: Path | None = None) -> dict[str, str]:
    env = support.pinned_env()
    env["AW_NO_REEXEC"] = "1"
    env["TMPDIR"] = str(tmpdir)
    if os.name == "nt":
        env["TEMP"] = str(tmpdir)
        env["TMP"] = str(tmpdir)
    if lock_dir is not None:
        env["AW_SUITE_LOCK_DIR"] = str(lock_dir)
    env.setdefault("AW_SUITE_SLOTS", "12")
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("PYTEST_CURRENT_TEST", None)
    return env


@pytest.mark.core
def test_process_tempdir_registry_cleans_and_resets_templates(tmp_path: Path) -> None:
    """Registered process template directories delete cleanly, reset globals, and rebuild."""
    isolated_tmp = tmp_path / "isolated_tmp"
    isolated_tmp.mkdir()

    # Record live worker paths before the subprocess runs so we prove they stay intact.
    live_orch = support.CONFORMING_ORCHESTRATOR
    live_aw_home = Path(os.environ["AW_HOME"])
    assert live_orch.is_file()
    assert live_aw_home.is_dir()

    probe_script = textwrap.dedent(
        """
        import os
        from pathlib import Path
        import tempfile

        from tests import conformance_matrix as cm
        from tests import record_builder as rb
        from tests import repo_template as rt
        from tests import support

        tmp_root = Path(os.environ["TMPDIR"]).resolve()

        def _fake_template(base_dir: Path) -> cm.InstalledProjectTemplate:
            proj = base_dir / "template_proj"
            home = base_dir / "template_home"
            xdg = base_dir / "template_xdg"
            proj.mkdir(parents=True, exist_ok=True)
            home.mkdir(parents=True, exist_ok=True)
            xdg.mkdir(parents=True, exist_ok=True)
            return cm.InstalledProjectTemplate(
                template_dir=proj,
                home_dir=home,
                xdg_config_home=xdg,
                baseline_status="",
                baseline_head="0" * 40,
            )

        cm.build_installed_project_template = _fake_template
        cm.build_seeded_project_template = _fake_template

        custom_dir = Path(tempfile.mkdtemp(prefix="aw-custom-reg-"))
        custom_reset_called = []
        support.register_process_tempdir(
            custom_dir, reset=lambda: custom_reset_called.append(True)
        )

        orch_dir = support.CONFORMING_ORCHESTRATOR.parent
        while orch_dir.parent != tmp_root and orch_dir != orch_dir.parent:
            orch_dir = orch_dir.parent
        init_tpl = support._get_init_repo_template()
        git_tpl = support._get_template_git_repo(with_commit=True, branch="main")
        repo_tpl = rt.get_template_repo()
        dry_ctx = rb._get_dry_run_context()
        dry_root = rb._DRY_RUN_ROOT
        inst_tpl = cm.get_installed_project_template()
        seed_tpl = cm.get_seeded_project_template()

        assert dry_ctx is not None
        assert dry_root is not None

        created_roots = [
            custom_dir,
            orch_dir,
            init_tpl.parent,
            git_tpl.parent,
            repo_tpl.parent,
            dry_root,
            inst_tpl.template_dir.parent,
            seed_tpl.template_dir.parent,
        ]
        for root in created_roots:
            assert root.is_dir(), f"expected materialized dir: {root}"
            assert root.resolve().parent == tmp_root, f"dir escaped TMPDIR: {root}"

        support.cleanup_process_tempdirs()

        for root in created_roots:
            assert not root.exists(), f"dir survived cleanup: {root}"

        assert custom_reset_called == [True]
        assert support._INIT_REPO_TEMPLATE is None
        assert support._TEMPLATE_GIT_REPOS == {}
        assert rt._TEMPLATE_DIR is None
        assert rb._DRY_RUN_ROOT is None
        assert cm._INSTALLED_TEMPLATE is None
        assert cm._SEEDED_TEMPLATE is None

        rebuilt_init = support._get_init_repo_template()
        rebuilt_git = support._get_template_git_repo(with_commit=True, branch="main")
        rebuilt_repo = rt.get_template_repo()
        rb._get_dry_run_context()
        rebuilt_dry = rb._DRY_RUN_ROOT
        rebuilt_inst = cm.get_installed_project_template()
        rebuilt_seed = cm.get_seeded_project_template()

        assert rebuilt_init.is_dir() and rebuilt_init != init_tpl
        assert rebuilt_git.is_dir() and rebuilt_git != git_tpl
        assert rebuilt_repo.is_dir() and rebuilt_repo != repo_tpl
        assert rebuilt_dry is not None and rebuilt_dry.is_dir() and rebuilt_dry != dry_root
        assert rebuilt_inst.template_dir.is_dir() and rebuilt_inst.template_dir != inst_tpl.template_dir
        assert rebuilt_seed.template_dir.is_dir() and rebuilt_seed.template_dir != seed_tpl.template_dir
        """
    )

    proc = subprocess.run(
        [sys.executable, "-c", probe_script],
        cwd=str(support.REPO_ROOT),
        env=_isolated_env(isolated_tmp),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    # Rebuilt directories must also be removed by the atexit backstop on process exit.
    assert sorted(p.name for p in isolated_tmp.iterdir()) == []
    # Live pytest worker sandbox and orchestrator must remain completely untouched.
    assert live_orch.is_file()
    assert live_aw_home.is_dir()


@pytest.mark.core
def test_run_full_suite_contains_tmpdir_across_branches_and_abnormal_exit(
    tmp_path: Path,
) -> None:
    """run_full_suite scopes TMPDIR across captured, streaming, and run_id branches."""
    repo = support.clone_template_git_repo(tmp_path / "repo")
    caller_tmp = tmp_path / "caller_tmp"
    caller_tmp.mkdir()
    lock_dir = tmp_path / "suite_locks"
    env = _isolated_env(caller_tmp, lock_dir=lock_dir)

    passing_child = textwrap.dedent(
        """
        import os
        from pathlib import Path
        import sys

        caller_root = Path(sys.argv[1]).resolve()
        scoped_tmp = Path(os.environ["TMPDIR"]).resolve()
        assert scoped_tmp.parent == caller_root, f"{scoped_tmp} not under {caller_root}"
        assert scoped_tmp.name.startswith("aw-st-"), f"unexpected prefix: {scoped_tmp.name}"
        leak = scoped_tmp / "nested" / "leftover"
        leak.mkdir(parents=True, exist_ok=True)
        (leak / "junk.txt").write_text("left behind by child", encoding="utf-8")
        print("1 passed in 0.01s")
        """
    )

    # Branch 1: stream=False passing run.
    res_pass = suite_cache.run_full_suite(
        repo,
        argv=[sys.executable, "-c", passing_child, str(caller_tmp)],
        use_cache=False,
        stream=False,
        env=env,
    )
    assert res_pass.passed is True, res_pass.stderr
    assert sorted(p.name for p in caller_tmp.iterdir()) == []

    # Branch 2: stream=True abnormal exit bypassing atexit via os._exit(2).
    crash_child = textwrap.dedent(
        """
        import atexit
        import os
        from pathlib import Path
        import shutil
        import sys

        caller_root = Path(sys.argv[1]).resolve()
        scoped_tmp = Path(os.environ["TMPDIR"]).resolve()
        assert scoped_tmp.parent == caller_root
        assert scoped_tmp.name.startswith("aw-st-")
        leak = scoped_tmp / "abandoned-worker" / "deep"
        leak.mkdir(parents=True, exist_ok=True)
        (leak / "orphan.bin").write_bytes(b"orphan")
        atexit.register(shutil.rmtree, str(leak), True)
        os._exit(2)
        """
    )
    res_crash = suite_cache.run_full_suite(
        repo,
        argv=[sys.executable, "-c", crash_child, str(caller_tmp)],
        use_cache=False,
        stream=True,
        env=env,
    )
    assert res_crash.passed is False
    assert res_crash.exit_code == 2
    assert sorted(p.name for p in caller_tmp.iterdir()) == []

    # Branch 3: run_id is not None (run_evidence.capture_command path) + os.environ restore.
    prior_tmpdir = os.environ.get("TMPDIR")
    res_capture = suite_cache.run_full_suite(
        repo,
        argv=[sys.executable, "-c", passing_child, str(caller_tmp)],
        use_cache=False,
        run_id="run-tmpcheck01",
        env=env,
    )
    assert res_capture.passed is True, res_capture.stderr
    assert os.environ.get("TMPDIR") == prior_tmpdir
    assert sorted(p.name for p in caller_tmp.iterdir()) == []


@pytest.mark.core
def test_run_full_suite_contains_tmpdir_across_confirming_rerun(tmp_path: Path) -> None:
    """Primary failure run and _confirm_failing_node_ids share one live suite TMPDIR and clean it."""
    repo = support.clone_template_git_repo(tmp_path / "repo")
    caller_tmp = tmp_path / "caller_tmp"
    caller_tmp.mkdir()
    lock_dir = tmp_path / "suite_locks"
    seen_log = tmp_path / "seen_tmpdirs.txt"

    helper = tmp_path / "failing_suite_child.py"
    helper.write_text(
        textwrap.dedent(
            """
            import os
            from pathlib import Path
            import sys
            import tempfile

            log_path = Path(sys.argv[1])
            caller_root = Path(sys.argv[2]).resolve()
            scoped_tmp = Path(os.environ["TMPDIR"]).resolve()
            assert scoped_tmp.parent == caller_root
            assert scoped_tmp.name.startswith("aw-st-")
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write(f"{scoped_tmp}\\n")
            leaked_dir = Path(tempfile.mkdtemp(prefix="child-leak-"))
            (leaked_dir / "marker").write_text("leaked", encoding="utf-8")
            sys.stdout.write("FAILED tests/test_fake.py::test_boom - AssertionError\\n")
            sys.stdout.write("1 failed in 0.01s\\n")
            sys.stdout.flush()
            os._exit(1)
            """
        ),
        encoding="utf-8",
    )

    res = suite_cache.run_full_suite(
        repo,
        argv=[sys.executable, str(helper), str(seen_log), str(caller_tmp)],
        use_cache=True,
        stream=False,
        env=_isolated_env(caller_tmp, lock_dir=lock_dir),
    )

    assert res.passed is False
    assert res.exit_code == 1
    assert res.confirmed is True
    recorded = [
        line.strip()
        for line in seen_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(recorded) == 2, f"expected primary + confirming rerun, got: {recorded}"
    assert recorded[0] == recorded[1], "primary and confirming rerun must share TMPDIR"
    assert sorted(p.name for p in caller_tmp.iterdir()) == []


@pytest.mark.core
def test_repaired_modules_leave_zero_entries_in_isolated_tmpdir(tmp_path: Path) -> None:
    """Targeted repaired tests from Orders 01-03 exit 0 with zero entries left in TMPDIR."""
    isolated_tmp = tmp_path / "isolated_tmp"
    isolated_tmp.mkdir()
    outside_basetemp = tmp_path / "basetemp"

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-o",
        "addopts=",
        "-p",
        "no:randomly",
        f"--basetemp={outside_basetemp}",
        "tests/test_ipd_dependency_statement_gate.py::HookRefusalTests::test_no_op_when_nothing_staged",
        "tests/test_ipd_dependency_check.py::FromSpecSchemaRecognitionTests::test_from_spec_does_not_raise_unknown_field",
        "tests/test_plans_archive.py::ShardMoveTests::test_pending_not_eligible",
        "tests/test_gate_answer_record_released.py::GateAnswerRecordReleasedTests::test_case_1_four_tokens_released_matches_outcome_release",
    ]
    proc = subprocess.run(
        cmd,
        cwd=str(support.REPO_ROOT),
        env=_isolated_env(isolated_tmp),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    assert sorted(p.name for p in isolated_tmp.iterdir()) == []

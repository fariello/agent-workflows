"""Behavioral tests for `agent_workflows.suite_cache` and `aw suite` (IPD `31pef-puk64` E-08).

All tests use isolated `git init` fixture repositories with their own `pytest.ini`,
`AW_NO_REEXEC=1`, and `PYTHONPATH` pointing at this checkout, so cache records are
written only under the fixture's `<git-common-dir>/aw-suite-cache` and never touch
this checkout's cache or working tree.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path
from unittest import mock

import pytest

from agent_workflows import platform_lock, runner_shared, suite_cache
from tests.support import (
    REPO_ROOT,
    RunResult,
    clean_git_env,
    clone_template_git_repo,
    register_process_tempdir,
    run_cli_inproc,
)


@pytest.fixture(autouse=True)
def _private_suite_lock_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    # Point AW_SUITE_LOCK_DIR at a private per-test directory so this module never waits
    # on machine-wide suite slots held by enclosing runs or peer drivers (backlog 34tak-toc33,
    # avoiding the 240s hang guard ceiling; same mechanism as 27yid-wig47 / 548fa71da).
    lock_dir = tmp_path / ".suite-locks"
    monkeypatch.setenv("AW_SUITE_LOCK_DIR", str(lock_dir))
    yield lock_dir


def _fixture_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env["AW_NO_REEXEC"] = "1"
    env["PYTHONPATH"] = str(REPO_ROOT)
    # Bound dummy 1-test fixture runs to 2 xdist workers instead of 6 on 12-CPU hosts while
    # still exercising real parallel xdist execution; tests that assert slot/worker math pass
    # explicit env dicts without calling _fixture_env.
    env.setdefault("AW_SUITE_SLOTS", "12")
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("PYTEST_CURRENT_TEST", None)
    if extra:
        env.update(extra)
    return env


_DEFAULT_TEST_SAMPLE_BODY = (
    "from pathlib import Path\n\n"
    "def test_ok():\n"
    "    Path('ran.ignored').write_text('1', encoding='utf-8')\n"
    "    assert 1 + 1 == 2\n"
)

_SUITE_FIXTURE_BASE_TEMPLATE: Path | None = None


def _reset_suite_fixture_base_template() -> None:
    global _SUITE_FIXTURE_BASE_TEMPLATE
    _SUITE_FIXTURE_BASE_TEMPLATE = None


def _get_suite_fixture_base_template() -> Path:
    """Build one per-worker committed base fixture repo on `clone_template_git_repo`."""
    global _SUITE_FIXTURE_BASE_TEMPLATE
    if (
        _SUITE_FIXTURE_BASE_TEMPLATE is not None
        and (_SUITE_FIXTURE_BASE_TEMPLATE / ".git").is_dir()
    ):
        return _SUITE_FIXTURE_BASE_TEMPLATE

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-suite-fixture-tpl-"))
    register_process_tempdir(tmp_root, reset=_reset_suite_fixture_base_template)
    tpl = clone_template_git_repo(tmp_root / "repo", with_commit=False)
    (tpl / ".gitignore").write_text(
        "*.ignored\n.pytest_cache/\n__pycache__/\n",
        encoding="utf-8",
    )
    (tpl / "pytest.ini").write_text(
        "[pytest]\naddopts = -q -p no:randomly -p no:cacheprovider -p no:cov -p no:anyio\ntestpaths = tests\n",
        encoding="utf-8",
    )
    tests_dir = tpl / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    (tests_dir / "test_sample.py").write_text(
        _DEFAULT_TEST_SAMPLE_BODY, encoding="utf-8"
    )
    c_env = clean_git_env()
    subprocess.run(
        ["git", "add", "-A"], cwd=tpl, env=c_env, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-qm", "initial fixture"],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    _SUITE_FIXTURE_BASE_TEMPLATE = tpl
    return tpl


def _init_fixture_repo(path: Path, *, test_body: str | None = None) -> Path:
    tpl = _get_suite_fixture_base_template()
    path.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        tpl,
        path,
        symlinks=True,
        dirs_exist_ok=True,
        copy_function=shutil.copy,
        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
    )
    if test_body is not None:
        (path / "tests" / "test_sample.py").write_text(test_body, encoding="utf-8")
        c_env = clean_git_env()
        subprocess.run(
            ["git", "add", "tests/test_sample.py"],
            cwd=path,
            env=c_env,
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "commit", "-qm", "custom fixture test"],
            cwd=path,
            env=c_env,
            check=True,
            capture_output=True,
        )
    return path


def _count_git_objects(repo: Path) -> int:
    proc = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--git-path", "objects"],
        check=True,
        capture_output=True,
        text=True,
    )
    obj_dir = (repo / proc.stdout.strip()).resolve()
    if not obj_dir.is_dir():
        return 0
    return sum(1 for p in obj_dir.rglob("*") if p.is_file())


def _run_aw_suite(
    repo: Path,
    *args: str,
    extra_env: dict[str, str] | None = None,
) -> RunResult:
    return run_cli_inproc(["suite", *args], cwd=repo, env=_fixture_env(extra_env))


def test_suite_key_stability_sensitivity_and_zero_side_effects(tmp_path: Path) -> None:
    """E-02 / E-08: key matches across clean checkouts, changes on tracked/untracked/env edits,
    ignores ignored files and -n flags, and leaves real index and object store untouched.
    """
    repo_a = _init_fixture_repo(tmp_path / "repo_a")
    repo_b = tmp_path / "repo_b"
    subprocess.run(
        ["git", "clone", "-q", str(repo_a), str(repo_b)],
        check=True,
        capture_output=True,
    )

    env = _fixture_env()
    status_before = subprocess.run(
        ["git", "-C", str(repo_a), "status", "--short"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    objects_before = _count_git_objects(repo_a)

    key_a = suite_cache.suite_key(repo_a, env=env)
    key_b = suite_cache.suite_key(repo_b, env=env)
    assert key_a.cacheable is True
    assert key_a.digest is not None
    assert key_a.digest == key_b.digest
    assert key_a.components["tree"] == key_b.components["tree"]

    # Varying -n / --numprocesses in argv does not change the key
    key_n2 = suite_cache.suite_key(
        repo_a, [sys.executable, "-m", "pytest", "-n", "2"], env=env
    )
    key_n8 = suite_cache.suite_key(
        repo_a, [sys.executable, "-m", "pytest", "--numprocesses=8"], env=env
    )
    assert key_n2.digest == key_a.digest
    assert key_n8.digest == key_a.digest

    # Adding a gitignored file does not change the key
    (repo_a / "scratch.ignored").write_text("ignored content\n", encoding="utf-8")
    key_ignored = suite_cache.suite_key(repo_a, env=env)
    assert key_ignored.digest == key_a.digest

    status_mid = subprocess.run(
        ["git", "-C", str(repo_a), "status", "--short"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    objects_mid = _count_git_objects(repo_a)
    assert status_mid == status_before
    assert objects_mid == objects_before

    # One-byte edit to a tracked file changes the key
    sample = repo_a / "tests" / "test_sample.py"
    orig_text = sample.read_text(encoding="utf-8")
    sample.write_text(orig_text + "\n", encoding="utf-8")
    key_tracked_edit = suite_cache.suite_key(repo_a, env=env)
    assert key_tracked_edit.digest != key_a.digest
    assert key_tracked_edit.components["tree"] != key_a.components["tree"]
    sample.write_text(orig_text, encoding="utf-8")
    assert suite_cache.suite_key(repo_a, env=env).digest == key_a.digest

    # Untracked non-ignored test file changes the key without mutating the real object store
    extra_test = repo_a / "tests" / "test_untracked.py"
    extra_test.write_text("def test_extra():\n    assert True\n", encoding="utf-8")
    objects_pre_untracked = _count_git_objects(repo_a)
    key_untracked = suite_cache.suite_key(repo_a, env=env)
    objects_post_untracked = _count_git_objects(repo_a)
    assert key_untracked.digest != key_a.digest
    assert key_untracked.components["tree"] != key_a.components["tree"]
    assert objects_post_untracked == objects_pre_untracked
    extra_test.unlink()

    # Setting PYTEST_ADDOPTS changes the key and does not persist raw env values
    env_with_addopts = dict(env)
    env_with_addopts["PYTEST_ADDOPTS"] = "-k test_ok --maxfail=1"
    key_env = suite_cache.suite_key(repo_a, env=env_with_addopts)
    assert key_env.digest != key_a.digest
    assert key_env.components["env"] != key_a.components["env"]
    assert "maxfail" not in json.dumps(key_env.components)

    # Non-git directory returns uncacheable SuiteKey(None, reason)
    non_git = tmp_path / "not_a_repo"
    non_git.mkdir()
    key_non_git = suite_cache.suite_key(non_git, env=env)
    assert key_non_git.cacheable is False
    assert key_non_git.digest is None
    assert key_non_git.reason != ""


def test_pass_stored_and_served(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03 / E-04 / E-05 / E-08: passing suite is stored under <git-common-dir>/aw-suite-cache
    and served on the second call without executing pytest again.
    """
    monkeypatch.setattr(
        suite_cache,
        "SUITE_CHECK_ARGV",
        (sys.executable, "-m", "pytest", "-n", "0"),
    )
    repo = _init_fixture_repo(tmp_path / "repo")
    marker = repo / "ran.ignored"
    assert not marker.exists()

    first = _run_aw_suite(repo, "--agent")
    assert first.returncode == 0, f"First run failed: {first.stderr}\n{first.stdout}"
    rec1 = json.loads(first.stdout.strip())
    assert rec1["schema"] == "aw.agent/v1"
    assert rec1["passed"] is True
    assert rec1["cached"] is False
    assert rec1["digest"]
    assert marker.exists(), "First run must have executed pytest and written marker"

    cache_dir = suite_cache.suite_cache_dir(repo)
    assert cache_dir is not None and cache_dir.is_dir()
    cache_files = list(cache_dir.glob("*.json"))
    assert len(cache_files) == 1
    assert not (repo / "aw-suite-cache").exists()

    # Remove marker and run again: must serve from cache without running pytest
    marker.unlink()
    second = _run_aw_suite(repo, "--agent")
    assert second.returncode == 0
    rec2 = json.loads(second.stdout.strip())
    assert rec2["passed"] is True
    assert rec2["cached"] is True
    assert rec2["digest"] == rec1["digest"]
    assert not marker.exists(), "Cached second run must not execute pytest"

    # Human mode on a cache hit prints the cached result line
    human_hit = _run_aw_suite(repo)
    assert human_hit.returncode == 0
    assert "aw suite: cached result for tree" in human_hit.stdout
    assert not marker.exists()

    # --no-cache forces a fresh run and still stores
    forced = _run_aw_suite(repo, "--no-cache", "--agent")
    assert forced.returncode == 0
    rec_forced = json.loads(forced.stdout.strip())
    assert rec_forced["cached"] is False
    assert marker.exists()

    # --explain reports hit on unchanged tree and differing component 'tree' after tracked edit
    explain_hit = _run_aw_suite(repo, "--explain", "--agent")
    assert explain_hit.returncode == 0
    exp_rec = json.loads(explain_hit.stdout.strip())
    assert exp_rec["cached"] is True
    assert exp_rec["digest"] == rec1["digest"]

    sample = repo / "tests" / "test_sample.py"
    sample.write_text(sample.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    explain_miss = _run_aw_suite(repo, "--explain", "--agent")
    assert explain_miss.returncode == 0
    exp_miss_rec = json.loads(explain_miss.stdout.strip())
    assert exp_miss_rec["cached"] is False
    assert exp_miss_rec["compared_digest"] == rec1["digest"]
    assert exp_miss_rec["differing_components"] == ["tree"]


def test_flaky_failure_not_stored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03 / E-08: a failure that passes on its confirming re-run is returned as failed
    but never stored in the cache.
    """
    monkeypatch.setattr(
        suite_cache,
        "SUITE_CHECK_ARGV",
        (sys.executable, "-m", "pytest", "-n", "0"),
    )
    flaky_body = (
        "from pathlib import Path\n\n"
        "def test_flaky():\n"
        "    marker = Path('flake_once.ignored')\n"
        "    if not marker.exists():\n"
        "        marker.write_text('failed_once', encoding='utf-8')\n"
        "        assert False, 'transient failure'\n"
        "    assert True\n"
    )
    repo = _init_fixture_repo(tmp_path / "flaky_repo", test_body=flaky_body)

    res = _run_aw_suite(repo, "--agent")
    assert res.returncode == 1
    rec = json.loads(res.stdout.strip())
    assert rec["passed"] is False
    assert rec["cached"] is False
    assert rec["confirmed"] is False

    cache_dir = suite_cache.suite_cache_dir(repo)
    assert cache_dir is not None
    assert list(cache_dir.glob("*.json")) == []


def test_reproducible_failure_stored_and_not_served_to_seam(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03 / E-06 / E-08: a reproducible failure is stored with confirmed=True after one
    confirming re-run, served to advisory `aw suite`, and NEVER served to a seam call
    (`serve_failures=False`).
    """
    monkeypatch.setattr(
        suite_cache,
        "SUITE_CHECK_ARGV",
        (sys.executable, "-m", "pytest", "-n", "0"),
    )
    fail_body = (
        "from pathlib import Path\n\n"
        "def test_always_fails():\n"
        "    p = Path('count.ignored')\n"
        "    n = int(p.read_text(encoding='utf-8')) if p.exists() else 0\n"
        "    p.write_text(str(n + 1), encoding='utf-8')\n"
        "    assert False, 'deterministic failure'\n"
    )
    repo = _init_fixture_repo(tmp_path / "fail_repo", test_body=fail_body)
    counter = repo / "count.ignored"

    first = _run_aw_suite(repo, "--agent")
    assert first.returncode == 1
    rec1 = json.loads(first.stdout.strip())
    assert rec1["passed"] is False
    assert rec1["cached"] is False
    assert rec1["confirmed"] is True
    # Ran once in full suite + once in confirming re-run of failing node id
    assert int(counter.read_text(encoding="utf-8")) == 2

    cache_dir = suite_cache.suite_cache_dir(repo)
    assert cache_dir is not None
    stored_files = list(cache_dir.glob("*.json"))
    assert len(stored_files) == 1
    stored_json = json.loads(stored_files[0].read_text(encoding="utf-8"))
    assert stored_json["passed"] is False
    assert stored_json["confirmed"] is True

    # Advisory CLI (`serve_failures=True`) serves the cached confirmed failure without running
    second = _run_aw_suite(repo, "--agent")
    assert second.returncode == 1
    rec2 = json.loads(second.stdout.strip())
    assert rec2["passed"] is False
    assert rec2["cached"] is True
    assert int(counter.read_text(encoding="utf-8")) == 2

    # Seam call (`serve_failures=False`) refuses to serve cached failure and runs again
    seam_res = suite_cache.run_full_suite(
        repo,
        argv=[sys.executable, "-m", "pytest", "-n", "0"],
        serve_failures=False,
        env=_fixture_env(),
    )
    assert seam_res.passed is False
    assert seam_res.cached is False
    assert int(counter.read_text(encoding="utf-8")) > 2


def test_collection_error_and_corrupt_or_expired_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03: collection errors with no node ids are never stored; corrupt records are ignored
    and overwritten; records older than 14 days are pruned; read-only cache dir fails open.
    """
    monkeypatch.setattr(
        suite_cache,
        "SUITE_CHECK_ARGV",
        (sys.executable, "-m", "pytest", "-n", "0"),
    )
    broken_body = "def test_broken(\n"
    broken_repo = _init_fixture_repo(tmp_path / "broken_repo", test_body=broken_body)
    res_broken = _run_aw_suite(broken_repo, "--agent")
    assert res_broken.returncode == 1
    cache_dir_broken = suite_cache.suite_cache_dir(broken_repo)
    assert cache_dir_broken is not None
    assert list(cache_dir_broken.glob("*.json")) == []

    # Corrupt and expired record handling on a passing repo
    repo = _init_fixture_repo(tmp_path / "clean_repo")
    env = _fixture_env()
    key = suite_cache.suite_key(repo, env=env)
    assert key.digest is not None
    cache_dir = suite_cache.suite_cache_dir(repo)
    assert cache_dir is not None
    cache_dir.mkdir(parents=True, exist_ok=True)

    # Plant a corrupt record at key.digest and an expired (>14d) record beside it
    corrupt_path = cache_dir / f"{key.digest}.json"
    corrupt_path.write_text("{not valid json", encoding="utf-8")
    expired_path = cache_dir / ("0" * 64 + ".json")
    expired_path.write_text(
        json.dumps(
            {
                "digest": "0" * 64,
                "passed": True,
                "exit_code": 0,
                "summary": "1 passed",
                "failures": [],
                "recorded_at": "2020-01-01T00:00:00Z",
            }
        ),
        encoding="utf-8",
    )
    old_ts = time.time() - (20 * 24 * 60 * 60)
    os.utime(expired_path, (old_ts, old_ts))

    assert suite_cache.read_cached_record(repo, key.digest) is None
    run_res = suite_cache.run_full_suite(
        repo,
        argv=[sys.executable, "-m", "pytest", "-n", "0"],
        env=env,
    )
    assert run_res.passed is True
    assert run_res.cached is False
    assert not expired_path.exists(), "Expired >14d record must be pruned on write"
    repaired = suite_cache.read_cached_record(repo, key.digest)
    assert repaired is not None and repaired["passed"] is True

    # Read-only cache dir fails open with one stderr note without failing the suite
    corrupt_path.unlink()
    if os.name == "nt":
        import shutil

        shutil.rmtree(cache_dir)
        cache_dir.write_text("not a directory", encoding="utf-8")
    else:
        cache_dir.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        ro_res = _run_aw_suite(repo, "--no-cache", "--agent")
        assert ro_res.returncode == 0
        assert "aw suite: cache write skipped" in ro_res.stderr
    finally:
        if os.name == "nt":
            if cache_dir.is_file():
                cache_dir.unlink()
            cache_dir.mkdir(parents=True, exist_ok=True)
        else:
            cache_dir.chmod(stat.S_IRWXU)


def test_narrowed_selection_refused(tmp_path: Path) -> None:
    """E-09 / E-08: narrowed selections exit 2 with SUITE_REFUSAL_MESSAGE and write no cache."""
    repo = _init_fixture_repo(tmp_path / "refusal_repo")
    cache_dir = suite_cache.suite_cache_dir(repo)
    assert cache_dir is not None

    for bad_args in (
        ("tests/x.py",),
        ("-k", "x"),
        ("-m", "slow"),
        ("t.py::test_a",),
    ):
        res = _run_aw_suite(repo, *bad_args)
        assert (
            res.returncode == 2
        ), f"Expected exit 2 for {bad_args}, got {res.returncode}"
        assert suite_cache.SUITE_REFUSAL_MESSAGE in res.stderr
        assert not cache_dir.exists() or list(cache_dir.glob("*.json")) == []


def test_worker_bound_from_aw_suite_slots(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """E-04 / E-08: AW_SUITE_SLOTS=3 with cpu_count=12 yields worker_count=4 and -n 4 in PYTEST_ADDOPTS."""
    monkeypatch.setattr(os, "cpu_count", lambda: 12)
    child_env, workers = suite_cache.build_suite_child_env(
        {"AW_SUITE_SLOTS": "3", "PYTEST_ADDOPTS": "-q"}
    )
    assert workers == 4
    assert child_env["PYTEST_ADDOPTS"] == "-q -n 4"

    # Default slots on 12 CPUs is max(1, 12 // 6) == 2 -> workers == 6
    default_env, default_workers = suite_cache.build_suite_child_env({})
    assert default_workers == 6
    assert "-n 6" in default_env["PYTEST_ADDOPTS"]

    # Invalid AW_SUITE_SLOTS warns once on stderr and falls back to default
    bad_env, bad_workers = suite_cache.build_suite_child_env(
        {"AW_SUITE_SLOTS": "not-an-int"}
    )
    captured = capsys.readouterr()
    assert bad_workers == 6
    assert "-n 6" in bad_env["PYTEST_ADDOPTS"]
    assert "invalid AW_SUITE_SLOTS" in captured.err


def test_runner_seams_cache_hit_miss_and_failure_rerun(tmp_path: Path) -> None:
    """E-06 / V-06: run_suite_check, start_suite_baseline, and make_integration_validation_runner
    route through run_full_suite, recording cached: True on a stored PASS, cached: False on a miss,
    and re-running (`cached: False`) when the stored record is a confirmed FAILURE.
    """
    repo = _init_fixture_repo(tmp_path / "seam_repo")
    base_commit = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()

    orig_suite_argv = list(runner_shared.SUITE_CHECK_ARGV)
    fast_suite_argv = (sys.executable, "-m", "pytest", "-n", "0")

    with (
        mock.patch.dict(os.environ, _fixture_env(), clear=False),
        mock.patch.object(runner_shared, "SUITE_CHECK_ARGV", fast_suite_argv),
    ):
        # 1. Seam 1 (`run_suite_check`): first call is a miss (`cached=False`), second is a hit (`cached=True`)
        sc_miss = runner_shared.run_suite_check(repo, "run-seamtest01")
        assert sc_miss.passing is True
        assert sc_miss.cached is False
        assert sc_miss.digest is not None

        sc_hit = runner_shared.run_suite_check(repo, "run-seamtest01")
        assert sc_hit.passing is True
        assert sc_hit.cached is True
        assert sc_hit.digest == sc_miss.digest

        # 2. Seam 2 (`start_suite_baseline`): detached baseline checkout at the same commit hits the shared cache
        # Keep orig_suite_argv (3-token `[python, "-m", "pytest"]`) because start_suite_baseline
        # only rewrites that exact 3-token form to `aw suite --agent --no-serve-failures`.
        run_obj, absent_obj = runner_shared.start_suite_baseline(
            repo,
            id6="31pef-puk64",
            attempt=1,
            base_commit=base_commit,
            argv=orig_suite_argv,
            extract_failures=runner_shared.extract_suite_failures,
            parse_summary=runner_shared.parse_suite_summary,
        )
        assert absent_obj is None
        assert run_obj is not None
        try:
            baseline = run_obj.collect(wait_seconds=30.0)
        finally:
            runner_shared.remove_suite_baseline_checkout(repo, run_obj.checkout)
        assert baseline.state == runner_shared.SUITE_BASELINE_COMPLETED
        assert baseline.exit_code == 0
        assert baseline.cached is True
        assert baseline.digest == sc_miss.digest
        assert baseline.as_record()["cached"] is True
        assert baseline.as_record()["digest"] == sc_miss.digest

        # 3. Seam 3 (`make_integration_validation_runner`): hits the shared cache on the same tree
        run_dir = tmp_path / "run_dir"
        run_dir.mkdir(parents=True, exist_ok=True)
        state: dict[str, object] = {
            "repo": str(repo),
            "run_id": "run-seamtest01",
            "options": {"validate": False},
        }
        item: dict[str, object] = {
            "id6": "31pef-puk64",
            "base_commit": base_commit,
            "lane_head": base_commit,
            "attempts": [],
        }
        reval_runner = runner_shared.make_integration_validation_runner(
            state,
            run_dir,
            item,
            suite_check=runner_shared.run_suite_check,
        )
        assert reval_runner("", ["tests/test_sample.py"]) is True
        reval_rec = item["post_merge_revalidation"]  # type: ignore[index]
        assert reval_rec["passed"] is True
        assert reval_rec["cached"] is True
        assert reval_rec["digest"] == sc_miss.digest

        # 4. Stored confirmed FAILURE is NEVER served to any of the 3 seams (`cached: False`)
        (repo / "tests" / "test_sample.py").write_text(
            "def test_fail():\n    assert False\n",
            encoding="utf-8",
        )
        subprocess.run(
            ["git", "-C", str(repo), "commit", "-am", "fail"],
            check=True,
            capture_output=True,
        )
        fail_commit = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

        # Populate a confirmed FAILURE record in the cache
        adv_fail = suite_cache.run_full_suite(
            repo,
            argv=[sys.executable, "-m", "pytest", "-n", "0"],
            use_cache=True,
            serve_failures=True,
            stream=False,
        )
        assert adv_fail.passed is False
        assert adv_fail.cached is False
        adv_fail_hit = suite_cache.run_full_suite(
            repo,
            argv=[sys.executable, "-m", "pytest", "-n", "0"],
            use_cache=True,
            serve_failures=True,
            stream=False,
        )
        assert adv_fail_hit.passed is False
        assert adv_fail_hit.cached is True

        # Seam 1 re-runs (`cached: False`)
        sc_fail = runner_shared.run_suite_check(repo, "run-seamtest02")
        assert sc_fail.passing is False
        assert sc_fail.cached is False
        assert sc_fail.digest == adv_fail.digest

        # Seam 2 re-runs (`cached: False`)
        run_fail, absent_fail = runner_shared.start_suite_baseline(
            repo,
            id6="31pef-puk64",
            attempt=2,
            base_commit=fail_commit,
            argv=orig_suite_argv,
            extract_failures=runner_shared.extract_suite_failures,
            parse_summary=runner_shared.parse_suite_summary,
        )
        assert absent_fail is None
        assert run_fail is not None
        try:
            baseline_fail = run_fail.collect(wait_seconds=30.0)
        finally:
            runner_shared.remove_suite_baseline_checkout(repo, run_fail.checkout)
        assert baseline_fail.state == runner_shared.SUITE_BASELINE_COMPLETED
        assert baseline_fail.exit_code != 0
        assert baseline_fail.cached is False
        assert baseline_fail.digest == adv_fail.digest

        # Seam 3 re-runs (`cached: False`)
        item_fail: dict[str, object] = {
            "id6": "31pef-puk64",
            "base_commit": fail_commit,
            "lane_head": fail_commit,
            "attempts": [],
        }
        reval_fail_runner = runner_shared.make_integration_validation_runner(
            state,
            run_dir,
            item_fail,
            suite_check=runner_shared.run_suite_check,
        )
        assert reval_fail_runner("", ["tests/test_sample.py"]) is False
        reval_fail_rec = item_fail["post_merge_revalidation"]  # type: ignore[index]
        assert reval_fail_rec["passed"] is False
        assert reval_fail_rec["cached"] is False
        assert reval_fail_rec["digest"] == adv_fail.digest


def test_rendered_prompts_contain_aw_suite(tmp_path: Path) -> None:
    """E-07 / V-07 / E-08: rendered execute, verify, and audit prompts each instruct running
    narrowed checks with `python3 -m pytest <test_file>` and the full suite with `aw suite`.
    """
    run_dir = tmp_path / "run"
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    (run_dir / "prompts").mkdir(parents=True, exist_ok=True)
    plan_path = tmp_path / "plan.ipd.md"
    plan_path.write_text("# Plan\n", encoding="utf-8")

    item = {
        "position": 1,
        "id6": "31pef-puk64",
        "setid": "suiteeff",
        "status": "in-progress",
        "configured_file": "plan.ipd.md",
        "attempts": [],
    }
    state = {
        "run_id": "run-prompttest",
        "repo": str(tmp_path),
        "options": {"self_finalize": True},
    }

    exec_prompt = runner_shared.build_prompt(
        item,
        state,
        run_dir,
        plan_path,
        recovery=False,
        lane_root=tmp_path,
        labels=runner_shared.OC_HOST_LABELS,
    )
    verify_prompt = runner_shared.build_verifier_prompt(
        item,
        state,
        run_dir,
        plan_path,
        labels=runner_shared.OC_HOST_LABELS,
    )
    audit_prompt = runner_shared.build_verifier_prompt(
        item,
        state,
        run_dir,
        plan_path,
        labels=runner_shared.OC_HOST_LABELS,
        audit=True,
        diff_basis="HEAD~1..HEAD",
    )

    for label, text in (
        ("execute", exec_prompt),
        ("verify", verify_prompt),
        ("audit", audit_prompt),
    ):
        assert "aw suite" in text, f"{label} prompt missing 'aw suite'"
        assert (
            "python3 -m pytest <test_file>" in text
        ), f"{label} prompt missing narrowed pytest guidance"


def test_suite_thorough_explain_differs_and_narrowed_selection_refused(
    tmp_path: Path,
) -> None:
    """E-06: aw suite --thorough --explain differs in argv digest from aw suite --explain,
    and --thorough with -k still exits 2 with SUITE_REFUSAL_MESSAGE.
    """
    repo = _init_fixture_repo(tmp_path / "repo_thorough")

    res_plain = _run_aw_suite(repo, "--explain", "--json")
    assert res_plain.returncode == 0, f"plain explain failed: {res_plain.stderr}"
    data_plain = json.loads(res_plain.stdout)

    res_thor = _run_aw_suite(repo, "--thorough", "--explain", "--json")
    assert res_thor.returncode == 0, f"thorough explain failed: {res_thor.stderr}"
    data_thor = json.loads(res_thor.stdout)

    assert data_plain["components"]["argv"] != data_thor["components"]["argv"]
    assert data_plain["digest"] != data_thor["digest"]

    res_refuse = _run_aw_suite(repo, "--thorough", "-k", "some_test")
    assert res_refuse.returncode == 2
    assert suite_cache.SUITE_REFUSAL_MESSAGE in res_refuse.stderr


def test_is_budget_only_failure_banner_exit_1_no_failures() -> None:
    assert suite_cache.is_budget_only_failure(
        exit_code=1,
        stdout="================================ CORE TIER BUDGET EXCEEDED ================================\n",
        stderr="",
        failures=(),
    )


def test_is_budget_only_failure_with_failing_test_line() -> None:
    assert not suite_cache.is_budget_only_failure(
        exit_code=1,
        stdout="================================ CORE TIER BUDGET EXCEEDED ================================\n",
        stderr="FAILED tests/x.py::t - AssertionError",
        failures=("FAILED tests/x.py::t",),
    )


def test_is_budget_only_failure_exit_0() -> None:
    assert not suite_cache.is_budget_only_failure(
        exit_code=0,
        stdout="================================ CORE TIER BUDGET EXCEEDED ================================\n",
        stderr="",
        failures=(),
    )


def test_is_budget_only_failure_with_not_enforced_marker() -> None:
    banner_with_marker = (
        "================================ CORE TIER BUDGET EXCEEDED ================================\n"
        "Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0\n"
    )
    assert not suite_cache.is_budget_only_failure(
        exit_code=1,
        stdout=banner_with_marker,
        stderr="",
        failures=(),
    )


def test_is_budget_only_failure_exit_2_with_banner() -> None:
    assert not suite_cache.is_budget_only_failure(
        exit_code=2,
        stdout="================================ CORE TIER BUDGET EXCEEDED ================================\n",
        stderr="",
        failures=(),
    )


def _make_budget_temp_project(tmp_path: Path, *, failing: bool = False) -> Path:
    from tests.test_core_tier_selection import CONFTEST_HOOKS

    tmp_path.mkdir(parents=True, exist_ok=True)
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        "[tool.pytest.ini_options]\n"
        'testpaths = ["tests"]\n'
        'markers = ["core: core tests"]\n',
        encoding="utf-8",
    )
    conftest = tmp_path / "conftest.py"
    conftest.write_text(CONFTEST_HOOKS, encoding="utf-8")
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    test_file = tests_dir / "test_demo.py"
    body = (
        "import pytest\n"
        "import time\n"
        "@pytest.mark.core\n"
        "def test_core_one():\n"
        "    time.sleep(0.05)\n"
        "    assert False\n"
        if failing
        else (
            "import pytest\n"
            "import time\n"
            "@pytest.mark.core\n"
            "def test_core_one():\n"
            "    time.sleep(0.05)\n"
        )
    )
    test_file.write_text(body, encoding="utf-8")
    return tmp_path


def test_run_full_suite_budget_only_failure_names_budget_in_reason(
    tmp_path: Path,
) -> None:
    from tests.test_core_tier_selection import _gate_env

    project = _make_budget_temp_project(tmp_path / "proj_budget")
    env = _gate_env(
        tmp_path / ".suite-locks", AW_CORE_BUDGET_ENFORCE="1", AW_TEST_LOADAVG="1"
    )
    res = suite_cache.run_full_suite(
        project,
        argv=[sys.executable, "-m", "pytest", "-q", "-o", "addopts=", "-n", "0"],
        use_cache=False,
        env=env,
    )
    assert not res.passed
    assert res.exit_code == 1
    assert res.failures == ()
    assert "wall-time budget" in res.reason


def test_run_full_suite_budget_control_with_failing_test(tmp_path: Path) -> None:
    from tests.test_core_tier_selection import _gate_env

    project = _make_budget_temp_project(tmp_path / "proj_control", failing=True)
    env = _gate_env(
        tmp_path / ".suite-locks", AW_CORE_BUDGET_ENFORCE="1", AW_TEST_LOADAVG="1"
    )
    res = suite_cache.run_full_suite(
        project,
        argv=[sys.executable, "-m", "pytest", "-q", "-o", "addopts=", "-n", "0"],
        use_cache=False,
        env=env,
    )
    assert not res.passed
    assert res.exit_code != 0
    assert len(res.failures) > 0
    assert "wall-time budget" not in res.reason


def test_module_suite_runs_ignore_a_contended_ambient_slot_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    xdg = tmp_path / "xdg"
    ambient_dir = xdg / "agent-workflows"
    ambient_dir.mkdir(parents=True, exist_ok=True)
    xdg.chmod(0o700)
    ambient_dir.chmod(0o700)

    monkeypatch.setenv("XDG_RUNTIME_DIR", str(xdg))
    monkeypatch.setenv("AW_SUITE_SLOTS", "1")
    monkeypatch.setenv("AW_SUITE_SLOT_TIMEOUT", "5")
    monkeypatch.delenv("AW_SUITE_SLOT_HELD", raising=False)

    repo = _init_fixture_repo(tmp_path / "repo")
    with platform_lock.held(ambient_dir / "suite-slot-0.lock"):
        res = suite_cache.run_full_suite(
            repo,
            argv=[sys.executable, "-m", "pytest", "-q", "-o", "addopts=", "-n", "0"],
            use_cache=False,
            stream=False,
            env=_fixture_env(),
        )

    assert res.passed is True
    assert res.slot["acquired"] is True
    assert res.slot["slot_index"] == 0
    assert res.slot["waited_seconds"] < 2.0
    assert "waiting for a test-suite slot" not in capfd.readouterr().err


def test_build_suite_child_env_scrubs_local_git_env_vars() -> None:
    """Linked-worktree git hooks export GIT_DIR/GIT_COMMON_DIR/etc.; child pytest must not inherit them."""
    dirty = {
        "GIT_DIR": "/outer/repo/.git/worktrees/snap",
        "GIT_WORK_TREE": "/outer/repo/.aw/worktrees/snap",
        "GIT_COMMON_DIR": "/outer/repo/.git",
        "GIT_INDEX_FILE": "/outer/repo/.git/worktrees/snap/index",
        "GIT_OBJECT_DIRECTORY": "/outer/repo/.git/objects",
        "GIT_CONFIG_PARAMETERS": "'core.bare=true'",
        "UNRELATED_VAR": "keep-me",
    }
    child_env, _ = suite_cache.build_suite_child_env(dirty)
    for var in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_COMMON_DIR",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_CONFIG_PARAMETERS",
    ):
        assert var not in child_env
    assert child_env["UNRELATED_VAR"] == "keep-me"


def test_suite_cli_slots_flag_respects_existing_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from agent_workflows import cli

    repo = _init_fixture_repo(tmp_path / "slots_repo")
    captured_envs: list[dict[str, str] | None] = []

    def _fake_run_full_suite(repo_arg, **kwargs):
        captured_envs.append(kwargs.get("env"))
        return suite_cache.SuiteRunResult(
            passed=True,
            exit_code=0,
            summary="1 passed",
            failures=(),
            duration_seconds=0.1,
            cached=False,
            digest="0" * 64,
            reason="ok",
            slot={"acquired": True, "slot_index": 0, "waited_seconds": 0.0},
        )

    monkeypatch.setattr(suite_cache, "run_full_suite", _fake_run_full_suite)
    monkeypatch.chdir(repo)

    monkeypatch.delenv("AW_SUITE_SLOTS", raising=False)
    rc1 = cli.main(["suite", "--slots", "1"])
    assert rc1 == 0
    assert captured_envs[-1] is not None
    assert captured_envs[-1]["AW_SUITE_SLOTS"] == "1"

    monkeypatch.setenv("AW_SUITE_SLOTS", "3")
    rc2 = cli.main(["suite", "--slots", "1"])
    assert rc2 == 0
    effective_env = captured_envs[-1] if captured_envs[-1] is not None else os.environ
    assert effective_env["AW_SUITE_SLOTS"] == "3"


def test_distributions_digest_monkeypatch_bypass_and_sys_path_invalidation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-01 / E-02: _distributions_digest bypasses its cache when importlib.metadata.distributions
    is monkeypatched and invalidates when a directory on sys.path changes.
    """

    class _FakeDist:
        def __init__(self, name: str, version: str) -> None:
            self.metadata = {"Name": name}
            self.version = version

    site_dir = tmp_path / "site_pkgs"
    site_dir.mkdir()
    monkeypatch.setattr(sys, "path", [str(site_dir)])

    digest_before = suite_cache._distributions_digest()
    assert digest_before == hashlib.sha256(b"").hexdigest()
    assert suite_cache._distributions_digest() == digest_before

    fake_v1 = [_FakeDist("Beta-Pkg", "2.0.0"), _FakeDist("alpha", "1.0.0")]
    expected_v1 = hashlib.sha256(
        "alpha==1.0.0\nbeta-pkg==2.0.0".encode("utf-8")
    ).hexdigest()
    with mock.patch.object(importlib.metadata, "distributions", lambda: list(fake_v1)):
        assert suite_cache._distributions_digest() == expected_v1

    fake_v2 = [_FakeDist("alpha", "1.1.0")]
    expected_v2 = hashlib.sha256("alpha==1.1.0".encode("utf-8")).hexdigest()
    with mock.patch.object(importlib.metadata, "distributions", lambda: list(fake_v2)):
        assert suite_cache._distributions_digest() == expected_v2
    assert expected_v1 != expected_v2

    before_mtime_ns = site_dir.stat().st_mtime_ns

    dist_info = site_dir / "aw_cache_probe_pkg-1.0.0.dist-info"
    dist_info.mkdir()
    (dist_info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: aw-cache-probe-pkg\nVersion: 1.0.0\n",
        encoding="utf-8",
    )
    after_st = site_dir.stat()
    if after_st.st_mtime_ns == before_mtime_ns:
        os.utime(site_dir, ns=(after_st.st_atime_ns, before_mtime_ns + 1_000_000_000))

    digest_after = suite_cache._distributions_digest()
    assert digest_after == hashlib.sha256(b"aw-cache-probe-pkg==1.0.0").hexdigest()
    assert digest_after != digest_before

    mid_mtime_ns = site_dir.stat().st_mtime_ns
    shutil.rmtree(dist_info)
    final_st = site_dir.stat()
    if final_st.st_mtime_ns == mid_mtime_ns:
        os.utime(site_dir, ns=(final_st.st_atime_ns, mid_mtime_ns + 1_000_000_000))

    digest_restored = suite_cache._distributions_digest()
    assert digest_restored == digest_before


def test_suite_key_unborn_head_and_non_git_directory(tmp_path: Path) -> None:
    """E-01 / E-02: suite_key computes a cacheable tree key with head=='' on an unborn-HEAD
    repository and returns cacheable is False on a non-git directory.
    """
    unborn = tmp_path / "unborn_repo"
    unborn.mkdir()
    c_env = clean_git_env()
    subprocess.run(
        ["git", "init", "-q", str(unborn)],
        env=c_env,
        check=True,
        capture_output=True,
    )
    (unborn / "staged.py").write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(
        ["git", "-C", str(unborn), "add", "staged.py"],
        env=c_env,
        check=True,
        capture_output=True,
    )
    (unborn / "untracked.py").write_text("EXTRA = 1\n", encoding="utf-8")

    env = _fixture_env()
    key1 = suite_cache.suite_key(unborn, env=env)
    assert key1.cacheable is True
    assert key1.digest is not None
    assert key1.head == ""
    assert key1.components["tree"]

    (unborn / "untracked.py").write_text("EXTRA = 2\n", encoding="utf-8")
    key2 = suite_cache.suite_key(unborn, env=env)
    assert key2.cacheable is True
    assert key2.digest is not None
    assert key2.head == ""
    assert key2.digest != key1.digest
    assert key2.components["tree"] != key1.components["tree"]

    non_git = tmp_path / "not_git_dir"
    non_git.mkdir()
    key_ng = suite_cache.suite_key(non_git, env=env)
    assert key_ng.cacheable is False
    assert key_ng.digest is None
    assert key_ng.head == ""
    assert key_ng.reason != ""

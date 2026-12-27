"""Tests for test-suite machine-wide slot lock and stall heartbeat (IPD 53sag-mew62 E-06).

Cells covered:
(a) two subprocesses calling suite_slot with AW_SUITE_SLOTS=1 serialize (recorded
    enter/exit timestamps prove non-overlap) and waiter prints waiting line naming holder pid;
(b) with 2 slots, two hold concurrently and a third waits;
(c) AW_SUITE_SLOT_TIMEOUT=2 runs anyway, prints warning and reports acquired=False;
(d) nested guard (E-03), both with and without AW_SUITE_SLOT_HELD=1 marker;
(e) heartbeat observer returns False on first poll, True after touch, False again with
    no further touch, and never raises on missing directory;
(f) holder killed with SIGKILL frees its slot for the next waiter despite leftover holder file;
(g) END TO END on each host (oc_runipd and agy_runipd) with a REAL child built by
    support.make_fake_executable driving stall_timeout 1.0, asserting heartbeat child is not
    reaped while control child raises StallTimeout.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import textwrap
import time
from pathlib import Path
from unittest import mock

import pytest

from agent_workflows import platform_lock, stall_progress, suite_cache
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support

_REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clean_slot_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AW_SUITE_SLOT_HELD", raising=False)


_WORKER_SCRIPT = textwrap.dedent("""
    import json
    import os
    import sys
    import time
    from pathlib import Path
    from agent_workflows import suite_cache

    log_file = Path(sys.argv[1])
    worker_id = sys.argv[2]
    hold_duration = float(sys.argv[3])
    started_file = Path(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4] else None
    release_file = Path(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[5] else None
    waiting_file = Path(sys.argv[6]) if len(sys.argv) > 6 and sys.argv[6] else None

    def _progress(msg):
        sys.stderr.write(f"{msg}\\n")
        sys.stderr.flush()
        if waiting_file is not None and not waiting_file.exists():
            waiting_file.write_text("waiting\\n", encoding="utf-8")

    with suite_cache.suite_slot(progress=_progress if waiting_file is not None else None) as slot:
        enter_mono = time.monotonic()
        enter_wall = time.time()
        if started_file is not None:
            started_file.write_text(str(os.getpid()), encoding="utf-8")
        if release_file is not None:
            deadline = time.monotonic() + hold_duration
            while not release_file.exists() and time.monotonic() < deadline:
                time.sleep(0.005)
        else:
            time.sleep(hold_duration)
        exit_mono = time.monotonic()
        exit_wall = time.time()
        record = {
            "id": worker_id,
            "pid": os.getpid(),
            "slot_acquired": slot.slot_acquired,
            "waited_seconds": slot.waited_seconds,
            "slot_index": slot.slot_index,
            "enter_mono": enter_mono,
            "exit_mono": exit_mono,
            "enter_wall": enter_wall,
            "exit_wall": exit_wall,
        }
        from agent_workflows import platform_lock
        log_lock = log_file.with_name(f"{log_file.name}.lock")
        lock_deadline = time.monotonic() + 10.0
        while True:
            try:
                with platform_lock.held(log_lock):
                    with log_file.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(record) + "\\n")
                break
            except (platform_lock.LockBusy, OSError):
                if time.monotonic() >= lock_deadline:
                    raise
                time.sleep(0.005)
""")

_HB_SECS = 5.0 if sys.platform == "win32" else 4.0
_STALL_SECS = 3.0 if sys.platform == "win32" else 2.5

_HEARTBEAT_CHILD_CODE = textwrap.dedent(f"""
    import os
    import sys
    import time
    from agent_workflows import suite_cache

    run_id = os.environ.get("AW_RUN_ID")
    item_id6 = os.environ.get("AW_ITEM_ID6")
    if not run_id or not item_id6:
        sys.exit(1)

    deadline = time.monotonic() + {_HB_SECS}
    while time.monotonic() < deadline:
        suite_cache.touch_heartbeat(run_id, item_id6)
        time.sleep(0.15)
    sys.exit(0)
""")

_CONTROL_CHILD_CODE = textwrap.dedent(f"""
    import sys
    import time
    time.sleep({_HB_SECS})
    sys.exit(0)
""")

_CONTROL_SUBCASE_SCRIPT = textwrap.dedent("""
    import json
    import sys
    from pathlib import Path
    from unittest import mock

    from agent_workflows import runner_shared
    from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd

    cfg = json.loads(sys.argv[1])
    host = cfg["host"]
    state = cfg["state"]
    run_dir = Path(cfg["run_dir"])
    item = cfg["item"]
    prompt_path = Path(cfg["prompt_path"])
    work_dir = cfg["work_dir"]

    try:
        if host == "oc":
            plan_path = Path(cfg["plan_path"])
            with (
                mock.patch(
                    "agent_workflows.runners.oc.observe_opencode_policy",
                    return_value="observed",
                ),
                mock.patch("agent_workflows.lane_containment.record_host_posture"),
            ):
                oc_runipd.run_opencode(
                    state=state,
                    run_dir=run_dir,
                    item=item,
                    plan_path=plan_path,
                    prompt_path=prompt_path,
                    attempt_no=2,
                    work_dir=work_dir,
                )
        elif host == "agy":
            with mock.patch("agent_workflows.lane_containment.record_host_posture"):
                agy_runipd.run_agy_turn(
                    state=state,
                    run_dir=run_dir,
                    item=item,
                    prompt_path=prompt_path,
                    attempt_no=2,
                    session_id=None,
                    use_continue=False,
                    work_dir=work_dir,
                )
        else:
            raise ValueError(f"unsupported host: {host!r}")
    except runner_shared.StallTimeout as exc:
        print(json.dumps({"raised": "StallTimeout", "detail": str(exc)}), flush=True)
        sys.exit(0)
    print(json.dumps({"raised": None}), flush=True)
    sys.exit(1)
""")


def _launch_control_subcase(
    cfg: dict[str, object], ctl_lock_dir: Path
) -> subprocess.Popen[str]:
    ctl_env = os.environ.copy()
    ctl_env["AW_SUITE_LOCK_DIR"] = str(ctl_lock_dir)
    ctl_env["PYTHONPATH"] = str(_REPO_ROOT)
    ctl_env.pop("AW_SUITE_SLOT_HELD", None)
    popen_kwargs: dict[str, object] = {}
    if os.name == "posix":
        popen_kwargs["start_new_session"] = True
    return subprocess.Popen(
        [sys.executable, "-c", _CONTROL_SUBCASE_SCRIPT, json.dumps(cfg)],
        cwd=_REPO_ROOT,
        env=ctl_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        **popen_kwargs,  # type: ignore[arg-type]
    )


def _reap_control_subcase(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    if os.name == "posix":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
    try:
        proc.kill()
    except OSError:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass


def _make_fake_agent_repo(root: Path):
    support.clone_template_git_repo(root, with_commit=True)

    worktree = root / "worktree"
    worktree.mkdir(parents=True, exist_ok=True)
    run_dir = root / ".aw" / "records" / "runs" / "run-test-e2e"
    (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
    prompt_path = root / "prompt.md"
    prompt_path.write_text("prompt text", encoding="utf-8")
    plan_path = root / "plan.ipd.md"
    plan_path.write_text("plan text", encoding="utf-8")
    return worktree, run_dir, prompt_path, plan_path


def test_two_subprocesses_serialize_and_print_waiting_line(tmp_path: Path):
    """Cell (a): two subprocesses calling suite_slot with AW_SUITE_SLOTS=1 serialize and waiter prints waiting line."""
    lock_dir = tmp_path / "lock"
    lock_dir.mkdir(mode=0o700)
    log_file = tmp_path / "log.jsonl"
    started1 = tmp_path / "p1.started"
    release1 = tmp_path / "p1.release"
    waiting2 = tmp_path / "p2.waiting"

    env_base = os.environ.copy()
    env_base["AW_SUITE_LOCK_DIR"] = str(lock_dir)
    env_base["AW_SUITE_SLOTS"] = "1"
    env_base["AW_SUITE_SLOT_POLL_INTERVAL"] = "0.01"
    env_base["PYTHONPATH"] = str(_REPO_ROOT)
    env_base.pop("AW_SUITE_SLOT_HELD", None)

    # Subprocess 1: holds slot until release1 is touched (or 15.0s timeout)
    p1 = subprocess.Popen(
        [
            sys.executable,
            "-c",
            _WORKER_SCRIPT,
            str(log_file),
            "w1",
            "15.0",
            str(started1),
            str(release1),
        ],
        env=env_base,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    deadline = time.monotonic() + 10.0
    while not started1.exists() and time.monotonic() < deadline:
        time.sleep(0.005)
    assert started1.exists(), "p1 did not start in time"

    # Subprocess 2: attempts to acquire slot, must wait until p1 releases
    p2 = subprocess.Popen(
        [
            sys.executable,
            "-c",
            _WORKER_SCRIPT,
            str(log_file),
            "w2",
            "0.01",
            "",
            "",
            str(waiting2),
        ],
        env=env_base,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    try:
        deadline = time.monotonic() + 10.0
        while not waiting2.exists() and time.monotonic() < deadline:
            time.sleep(0.005)
        assert waiting2.exists(), "p2 did not start waiting in time"
    finally:
        release1.write_text("release", encoding="utf-8")

    out1, err1 = p1.communicate(timeout=15)
    out2, err2 = p2.communicate(timeout=15)

    assert p1.returncode == 0, f"p1 failed: {err1}"
    assert p2.returncode == 0, f"p2 failed: {err2}"

    p1_pid = int(started1.read_text(encoding="utf-8").strip())
    assert f"pid {p1_pid}" in err2
    assert "waiting for a test-suite slot" in err2

    records = [
        json.loads(line)
        for line in log_file.read_text(encoding="utf-8").strip().splitlines()
    ]
    assert len(records) == 2
    r1 = next(r for r in records if r["id"] == "w1")
    r2 = next(r for r in records if r["id"] == "w2")

    assert r1["slot_acquired"] is True
    assert r2["slot_acquired"] is True
    assert r2["waited_seconds"] > 0
    assert r2["enter_wall"] >= r1["exit_wall"] - 0.5


def test_two_slots_concurrent_and_third_waits(tmp_path: Path):
    """Cell (b): with 2 slots, two hold concurrently and a third waits."""
    lock_dir = tmp_path / "lock"
    lock_dir.mkdir(mode=0o700)
    log_file = tmp_path / "log.jsonl"
    started1 = tmp_path / "p1.started"
    started2 = tmp_path / "p2.started"
    release1 = tmp_path / "p1.release"
    release2 = tmp_path / "p2.release"
    waiting3 = tmp_path / "p3.waiting"

    env_base = os.environ.copy()
    env_base["AW_SUITE_LOCK_DIR"] = str(lock_dir)
    env_base["AW_SUITE_SLOTS"] = "2"
    env_base["AW_SUITE_SLOT_POLL_INTERVAL"] = "0.01"
    env_base["PYTHONPATH"] = str(_REPO_ROOT)
    env_base.pop("AW_SUITE_SLOT_HELD", None)

    p1 = subprocess.Popen(
        [
            sys.executable,
            "-c",
            _WORKER_SCRIPT,
            str(log_file),
            "w1",
            "15.0",
            str(started1),
            str(release1),
        ],
        env=env_base,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    p2 = subprocess.Popen(
        [
            sys.executable,
            "-c",
            _WORKER_SCRIPT,
            str(log_file),
            "w2",
            "15.0",
            str(started2),
            str(release2),
        ],
        env=env_base,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    deadline = time.monotonic() + 10.0
    while (
        not started1.exists() or not started2.exists()
    ) and time.monotonic() < deadline:
        time.sleep(0.005)
    assert started1.exists() and started2.exists(), "p1 or p2 did not start in time"

    p3 = subprocess.Popen(
        [
            sys.executable,
            "-c",
            _WORKER_SCRIPT,
            str(log_file),
            "w3",
            "0.01",
            "",
            "",
            str(waiting3),
        ],
        env=env_base,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    try:
        deadline = time.monotonic() + 10.0
        while not waiting3.exists() and time.monotonic() < deadline:
            time.sleep(0.005)
        assert waiting3.exists(), "p3 did not start waiting in time"
    finally:
        release1.write_text("release", encoding="utf-8")
        release2.write_text("release", encoding="utf-8")

    out1, err1 = p1.communicate(timeout=15)
    out2, err2 = p2.communicate(timeout=15)
    out3, err3 = p3.communicate(timeout=15)

    assert p1.returncode == 0, f"p1 failed: {err1}"
    assert p2.returncode == 0, f"p2 failed: {err2}"
    assert p3.returncode == 0, f"p3 failed: {err3}"
    assert "waiting for a test-suite slot" in err3

    records = [
        json.loads(line)
        for line in log_file.read_text(encoding="utf-8").strip().splitlines()
    ]
    assert len(records) == 3
    r1 = next(r for r in records if r["id"] == "w1")
    r2 = next(r for r in records if r["id"] == "w2")
    r3 = next(r for r in records if r["id"] == "w3")

    # w1 and w2 overlapped:
    assert r1["enter_wall"] < r2["exit_wall"]
    assert r2["enter_wall"] < r1["exit_wall"]

    # w3 waited for one of them:
    earliest_exit = min(r1["exit_wall"], r2["exit_wall"])
    assert r3["enter_wall"] >= earliest_exit - 0.5
    assert r3["waited_seconds"] > 0


def test_slot_timeout_runs_anyway_with_warning(tmp_path: Path):
    """Cell (c): AW_SUITE_SLOT_TIMEOUT=2 runs anyway, prints warning and reports acquired=False."""
    lock_dir = tmp_path / "lock"
    lock_dir.mkdir(mode=0o700)
    log_file = tmp_path / "log.jsonl"
    started1 = tmp_path / "p1.started"
    release1 = tmp_path / "p1.release"

    env_base = os.environ.copy()
    env_base["AW_SUITE_LOCK_DIR"] = str(lock_dir)
    env_base["AW_SUITE_SLOTS"] = "1"
    env_base["PYTHONPATH"] = str(_REPO_ROOT)
    env_base.pop("AW_SUITE_SLOT_HELD", None)

    p1 = subprocess.Popen(
        [
            sys.executable,
            "-c",
            _WORKER_SCRIPT,
            str(log_file),
            "w1",
            "15.0",
            str(started1),
            str(release1),
        ],
        env=env_base,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    deadline = time.monotonic() + 5.0
    while not started1.exists() and time.monotonic() < deadline:
        time.sleep(0.005)
    assert started1.exists(), "p1 did not start in time"

    env2 = env_base.copy()
    env2["AW_SUITE_SLOT_TIMEOUT"] = "0.6"
    env2["AW_SUITE_SLOT_POLL_INTERVAL"] = "0.03"
    p2 = subprocess.Popen(
        [sys.executable, "-c", _WORKER_SCRIPT, str(log_file), "w2", "0.01"],
        env=env2,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    try:
        out2, err2 = p2.communicate(timeout=10)
    finally:
        release1.write_text("release", encoding="utf-8")
        p1.communicate(timeout=10)

    assert p2.returncode == 0, f"p2 failed: {err2}"
    assert "timed out waiting for test-suite slot" in err2
    assert "running anyway without a slot" in err2

    records = [
        json.loads(line)
        for line in log_file.read_text(encoding="utf-8").strip().splitlines()
    ]
    r2 = next(r for r in records if r["id"] == "w2")
    assert r2["slot_acquired"] is False
    assert r2["waited_seconds"] >= 0.55


def test_nested_guard_with_and_without_marker(tmp_path: Path):
    """Cell (d): nested guard (E-03), both with and without AW_SUITE_SLOT_HELD=1."""
    lock_dir = tmp_path / "lock"
    lock_dir.mkdir(mode=0o700)

    env_base = os.environ.copy()
    env_base["AW_SUITE_LOCK_DIR"] = str(lock_dir)
    env_base["AW_SUITE_SLOTS"] = "1"
    env_base["AW_SUITE_SLOT_TIMEOUT"] = "0.4"
    env_base["AW_SUITE_SLOT_POLL_INTERVAL"] = "0.05"
    env_base.pop("AW_SUITE_SLOT_HELD", None)

    with suite_cache.suite_slot(env=env_base) as parent_slot:
        assert parent_slot.slot_acquired is True

        # Nested call WITH marker: acquires immediately without waiting
        nested_env = env_base.copy()
        nested_env["AW_SUITE_SLOT_HELD"] = "1"
        t0 = time.monotonic()
        with suite_cache.suite_slot(env=nested_env) as nested_slot:
            assert nested_slot.slot_acquired is True
            assert nested_slot.waited_seconds == 0.0
        elapsed_nested = time.monotonic() - t0
        assert elapsed_nested < 0.1

        # Nested call WITHOUT marker: attempts to acquire, waits and times out
        unmarked_env = env_base.copy()
        unmarked_env.pop("AW_SUITE_SLOT_HELD", None)
        t0 = time.monotonic()
        with suite_cache.suite_slot(env=unmarked_env) as unmarked_slot:
            assert unmarked_slot.slot_acquired is False
            assert unmarked_slot.waited_seconds >= 0.35
        elapsed_unmarked = time.monotonic() - t0
        assert elapsed_unmarked >= 0.35


def test_heartbeat_observer_lifecycle_and_nonexistent_dir(tmp_path: Path):
    """Cell (e): heartbeat observer returns False on first poll, True after touch, False again, and never raises on missing dir."""
    missing_dir = tmp_path / "nonexistent" / "dir"
    env = os.environ.copy()
    env["AW_SUITE_LOCK_DIR"] = str(missing_dir)

    obs = stall_progress.SuiteHeartbeatObserver("run-test-1", "abc123")
    with mock.patch.dict(os.environ, env):
        assert obs.poll() is False
        assert obs.poll() is False

    valid_dir = tmp_path / "valid_lock"
    valid_dir.mkdir(mode=0o700)
    env["AW_SUITE_LOCK_DIR"] = str(valid_dir)

    with mock.patch.dict(os.environ, env):
        obs2 = stall_progress.SuiteHeartbeatObserver("run-test-2", "def456")
        assert obs2.poll() is False

        suite_cache.touch_heartbeat("run-test-2", "def456", env=env)
        hb_path = suite_cache.heartbeat_path("run-test-2", "def456", env=env)
        assert hb_path is not None and hb_path.exists()
        st = hb_path.stat()
        os.utime(hb_path, (st.st_atime - 2.0, st.st_mtime - 2.0))
        assert obs2.poll() is True
        assert obs2.poll() is False

        suite_cache.touch_heartbeat("run-test-2", "def456", env=env)
        assert obs2.poll() is True

        suite_cache.remove_heartbeat_file("run-test-2", "def456", env=env)
        assert not hb_path.exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX SIGKILL recovery test only")
def test_dead_holder_frees_slot_despite_leftover_file(tmp_path: Path):
    """Cell (f): holder killed with SIGKILL frees its slot for the next waiter despite leftover holder file."""
    lock_dir = tmp_path / "lock"
    lock_dir.mkdir(mode=0o700)
    log_file = tmp_path / "log.jsonl"
    started1 = tmp_path / "p1.started"

    env_base = os.environ.copy()
    env_base["AW_SUITE_LOCK_DIR"] = str(lock_dir)
    env_base["AW_SUITE_SLOTS"] = "1"
    env_base["AW_SUITE_SLOT_POLL_INTERVAL"] = "0.01"
    env_base["PYTHONPATH"] = str(_REPO_ROOT)
    env_base.pop("AW_SUITE_SLOT_HELD", None)

    p1 = subprocess.Popen(
        [
            sys.executable,
            "-c",
            _WORKER_SCRIPT,
            str(log_file),
            "w1",
            "60.0",
            str(started1),
        ],
        env=env_base,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    deadline = time.monotonic() + 5.0
    while not started1.exists() and time.monotonic() < deadline:
        time.sleep(0.005)
    assert started1.exists(), "p1 did not start in time"

    holder_file = lock_dir / "suite-slot-0.holder.json"
    assert holder_file.exists()
    p1_pid = int(started1.read_text(encoding="utf-8").strip())

    os.kill(p1_pid, signal.SIGKILL)
    p1.wait()

    assert holder_file.exists()

    p2 = subprocess.Popen(
        [sys.executable, "-c", _WORKER_SCRIPT, str(log_file), "w2", "0.01"],
        env=env_base,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    out2, err2 = p2.communicate(timeout=10)
    assert p2.returncode == 0, f"p2 failed: {err2}"

    records = [
        json.loads(line)
        for line in log_file.read_text(encoding="utf-8").strip().splitlines()
    ]
    r2 = next(r for r in records if r["id"] == "w2")
    assert r2["slot_acquired"] is True


def test_stall_watchdog_heartbeat_e2e_oc(tmp_path: Path):
    """Cell (g) OpenCode: child touching heartbeat is not reaped; control child is reaped with StallTimeout."""
    lock_dir = tmp_path / "lock"
    lock_dir.mkdir(mode=0o700)

    worktree, run_dir, prompt_path, plan_path = _make_fake_agent_repo(tmp_path)
    (tmp_path / "bin").mkdir(parents=True, exist_ok=True)
    hb_child = support.make_fake_executable(
        tmp_path / "bin" / "hb_child", _HEARTBEAT_CHILD_CODE
    )
    ctl_child = support.make_fake_executable(
        tmp_path / "bin" / "ctl_child", _CONTROL_CHILD_CODE
    )

    ctl_root = tmp_path / "ctl"
    ctl_worktree, ctl_run_dir, ctl_prompt_path, ctl_plan_path = _make_fake_agent_repo(
        ctl_root
    )
    ctl_lock_dir = ctl_root / "lock"
    ctl_lock_dir.mkdir(mode=0o700, parents=True, exist_ok=True)

    item = {"position": 1, "id6": "abc123", "setid": "demo"}
    ctl_item = {"position": 1, "id6": "abc124", "setid": "demo"}

    env_patch = {
        "AW_SUITE_LOCK_DIR": str(lock_dir),
        "PYTHONPATH": str(_REPO_ROOT),
    }

    # 2. Launch control child in an isolated subprocess BEFORE subcase 1 so its _STALL_SECS wait
    #    overlaps underneath the in-process _HB_SECS heartbeat wait without sharing global state.
    ctl_cfg = {
        "host": "oc",
        "state": {
            "run_id": "run-test-e2e-ctl",
            "options": {
                "opencode": str(ctl_child),
                "stall_timeout": _STALL_SECS,
                "timeout": 10.0,
            },
            "repo": str(ctl_root),
            "queue": [],
        },
        "run_dir": str(ctl_run_dir),
        "item": ctl_item,
        "plan_path": str(ctl_plan_path),
        "prompt_path": str(ctl_prompt_path),
        "work_dir": str(ctl_worktree),
    }
    ctl_budget = 25.0 if sys.platform == "win32" else 15.0
    t0 = time.monotonic()
    ctl_proc = _launch_control_subcase(ctl_cfg, ctl_lock_dir)
    try:
        with mock.patch.dict(os.environ, env_patch):
            os.environ.pop("AW_SUITE_SLOT_HELD", None)

            # 1. Heartbeat child: silent on stdout for _HB_SECS, touches heartbeat every 0.15s -> NOT reaped
            state_hb = {
                "run_id": "run-test-e2e",
                "options": {
                    "opencode": str(hb_child),
                    "stall_timeout": _STALL_SECS,
                    "timeout": 10.0,
                },
                "repo": str(tmp_path),
                "queue": [],
            }
            with (
                mock.patch(
                    "agent_workflows.runners.oc.observe_opencode_policy",
                    return_value="observed",
                ),
                mock.patch("agent_workflows.lane_containment.record_host_posture"),
            ):
                rc, session_id, log_path, argv = oc_runipd.run_opencode(
                    state=state_hb,
                    run_dir=run_dir,
                    item=item,
                    plan_path=plan_path,
                    prompt_path=prompt_path,
                    attempt_no=1,
                    work_dir=str(worktree),
                )
                assert rc == 0
                hb_file = suite_cache.heartbeat_path("run-test-e2e", "abc123")
                assert hb_file is not None and not hb_file.exists()

        remaining = max(0.5, ctl_budget - (time.monotonic() - t0))
        ctl_out, ctl_err = ctl_proc.communicate(timeout=remaining)
    finally:
        _reap_control_subcase(ctl_proc)

    ctl_combined = ctl_out + ctl_err
    assert ctl_proc.returncode == 0, f"oc control child failed: {ctl_combined}"
    ctl_lines = [line for line in ctl_out.splitlines() if line.strip()]
    assert ctl_lines, f"oc control child produced no stdout: {ctl_combined}"
    ctl_payload = json.loads(ctl_lines[-1])
    assert ctl_payload.get("raised") == "StallTimeout", ctl_combined


def test_stall_watchdog_heartbeat_e2e_agy(tmp_path: Path):
    """Cell (g) Agy: child touching heartbeat is not reaped; control child is reaped with StallTimeout."""
    lock_dir = tmp_path / "lock"
    lock_dir.mkdir(mode=0o700)

    worktree, run_dir, prompt_path, _ = _make_fake_agent_repo(tmp_path)
    (tmp_path / "bin").mkdir(parents=True, exist_ok=True)
    hb_child = support.make_fake_executable(
        tmp_path / "bin" / "hb_agy_child", _HEARTBEAT_CHILD_CODE
    )
    ctl_child = support.make_fake_executable(
        tmp_path / "bin" / "ctl_agy_child", _CONTROL_CHILD_CODE
    )

    ctl_root = tmp_path / "ctl"
    ctl_worktree, ctl_run_dir, ctl_prompt_path, _ = _make_fake_agent_repo(ctl_root)
    ctl_lock_dir = ctl_root / "lock"
    ctl_lock_dir.mkdir(mode=0o700, parents=True, exist_ok=True)

    item = {"position": 1, "id6": "xyz789", "setid": "demo"}
    ctl_item = {"position": 1, "id6": "xyz790", "setid": "demo"}

    env_patch = {
        "AW_SUITE_LOCK_DIR": str(lock_dir),
        "PYTHONPATH": str(_REPO_ROOT),
    }

    # 2. Launch control child in an isolated subprocess BEFORE subcase 1 so its _STALL_SECS wait
    #    overlaps underneath the in-process _HB_SECS heartbeat wait without sharing global state.
    ctl_cfg = {
        "host": "agy",
        "state": {
            "run_id": "run-test-e2e-agy-ctl",
            "options": {
                "agy_executable": str(ctl_child),
                "stall_timeout": _STALL_SECS,
                "timeout": 10.0,
            },
            "repo": str(ctl_root),
            "queue": [],
        },
        "run_dir": str(ctl_run_dir),
        "item": ctl_item,
        "prompt_path": str(ctl_prompt_path),
        "work_dir": str(ctl_worktree),
    }
    ctl_budget = 25.0 if sys.platform == "win32" else 15.0
    t0 = time.monotonic()
    ctl_proc = _launch_control_subcase(ctl_cfg, ctl_lock_dir)
    try:
        with mock.patch.dict(os.environ, env_patch):
            os.environ.pop("AW_SUITE_SLOT_HELD", None)

            # 1. Heartbeat child: silent on stdout for _HB_SECS, touches heartbeat every 0.15s -> NOT reaped
            state_hb = {
                "run_id": "run-test-e2e-agy",
                "options": {
                    "agy_executable": str(hb_child),
                    "stall_timeout": _STALL_SECS,
                    "timeout": 10.0,
                },
                "repo": str(tmp_path),
                "queue": [],
            }
            with mock.patch("agent_workflows.lane_containment.record_host_posture"):
                rc, session_id, log_path, argv = agy_runipd.run_agy_turn(
                    state=state_hb,
                    run_dir=run_dir,
                    item=item,
                    prompt_path=prompt_path,
                    attempt_no=1,
                    session_id=None,
                    use_continue=False,
                    work_dir=str(worktree),
                )
                assert rc == 0
                hb_file = suite_cache.heartbeat_path("run-test-e2e-agy", "xyz789")
                assert hb_file is not None and not hb_file.exists()

        remaining = max(0.5, ctl_budget - (time.monotonic() - t0))
        ctl_out, ctl_err = ctl_proc.communicate(timeout=remaining)
    finally:
        _reap_control_subcase(ctl_proc)

    ctl_combined = ctl_out + ctl_err
    assert ctl_proc.returncode == 0, f"agy control child failed: {ctl_combined}"
    ctl_lines = [line for line in ctl_out.splitlines() if line.strip()]
    assert ctl_lines, f"agy control child produced no stdout: {ctl_combined}"
    ctl_payload = json.loads(ctl_lines[-1])
    assert ctl_payload.get("raised") == "StallTimeout", ctl_combined


def test_unit_tests_calling_run_suite_check_ignore_held_host_slots(tmp_path: Path):
    """Prove pytest and unittest harnesses isolate AW_SUITE_LOCK_DIR from held host slots (backlog 74dod-vaz90)."""
    xdg_dir = tmp_path / "xdg"
    ambient_dir = xdg_dir / "agent-workflows"
    xdg_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    ambient_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name != "nt":
        os.chmod(xdg_dir, 0o700)
        os.chmod(ambient_dir, 0o700)

    handles: list[platform_lock.LockHandle] = []
    try:
        for slot_idx in (0, 1):
            handles.append(
                platform_lock.acquire(
                    ambient_dir / f"suite-slot-{slot_idx}.lock", blocking=False
                )
            )

        # Positive control: unisolated caller pointing at XDG_RUNTIME_DIR cannot acquire a slot.
        control_env = os.environ.copy()
        control_env.pop("AW_SUITE_LOCK_DIR", None)
        control_env.pop("AW_SUITE_SLOT_HELD", None)
        control_env["XDG_RUNTIME_DIR"] = str(xdg_dir)
        control_env["AW_SUITE_SLOTS"] = "2"
        control_env["AW_SUITE_SLOT_TIMEOUT"] = "0.15"
        control_env["AW_SUITE_SLOT_POLL_INTERVAL"] = "0.02"
        with suite_cache.suite_slot(env=control_env) as outcome:
            assert outcome.slot_acquired is False

        # Pytest host-global fallback check, inherited AW_SUITE_LOCK_DIR override check, and
        # unittest backstop check are independent verification subprocesses against the same held
        # ambient host slots; launch them concurrently and collect shortest-to-longest timeout.
        fallback_env = os.environ.copy()
        for key in (
            "AW_SUITE_LOCK_DIR",
            "AW_SUITE_SLOT_HELD",
            "PYTEST_ADDOPTS",
            "PYTEST_PLUGINS",
        ):
            fallback_env.pop(key, None)
        fallback_env["XDG_RUNTIME_DIR"] = str(xdg_dir)
        fallback_env["AW_SUITE_SLOTS"] = "2"
        fallback_env["AW_SUITE_SLOT_TIMEOUT"] = "240"
        fallback_env["AW_SUITE_SLOT_POLL_INTERVAL"] = "0.05"
        fallback_env["PYTHONPATH"] = str(_REPO_ROOT)

        override_env = os.environ.copy()
        for key in ("AW_SUITE_SLOT_HELD", "PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
            override_env.pop(key, None)
        override_env["AW_SUITE_LOCK_DIR"] = str(ambient_dir)
        override_env["AW_SUITE_SLOTS"] = "2"
        override_env["AW_SUITE_SLOT_TIMEOUT"] = "240"
        override_env["AW_SUITE_SLOT_POLL_INTERVAL"] = "0.05"
        override_env["PYTHONPATH"] = str(_REPO_ROOT)

        unittest_env = os.environ.copy()
        unittest_env.pop("AW_SUITE_LOCK_DIR", None)
        unittest_env.pop("AW_SUITE_SLOT_HELD", None)
        unittest_env["XDG_RUNTIME_DIR"] = str(xdg_dir)
        unittest_env["AW_SUITE_SLOTS"] = "2"
        unittest_env["AW_SUITE_SLOT_TIMEOUT"] = "5"
        unittest_env["PYTHONPATH"] = str(_REPO_ROOT)

        unittest_probe = textwrap.dedent("""
            import json
            import os
            import sys
            import tests  # noqa: F401 - installs unittest suite-lock backstop
            from agent_workflows import suite_cache

            with suite_cache.suite_slot() as slot:
                print(
                    json.dumps(
                        {
                            "conftest_loaded": "conftest" in sys.modules,
                            "lock_dir": os.environ.get("AW_SUITE_LOCK_DIR", ""),
                            "slot_acquired": slot.slot_acquired,
                            "waited_seconds": slot.waited_seconds,
                        }
                    )
                )
        """)

        fallback_budget = 180.0 if os.name == "nt" else 60.0
        override_budget = 120.0 if os.name == "nt" else 45.0
        unittest_budget = 15.0

        procs: list[subprocess.Popen[str]] = []
        try:
            t0 = time.monotonic()
            fallback_proc = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-o",
                    "addopts=",
                    "-p",
                    "no:xdist",
                    "-p",
                    "no:randomly",
                    "-p",
                    "no:cacheprovider",
                    "tests/test_capture_command_contract.py::test_run_suite_check_records_are_schema_valid",
                    "tests/test_receipt_lane_record.py::TestReceiptLaneRecord::test_case_e_one_site_both_hosts",
                ],
                cwd=_REPO_ROOT,
                env=fallback_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            procs.append(fallback_proc)

            override_proc = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-o",
                    "addopts=",
                    "-p",
                    "no:xdist",
                    "-p",
                    "no:randomly",
                    "-p",
                    "no:cacheprovider",
                    "tests/test_capture_command_contract.py::test_run_suite_check_records_are_schema_valid",
                ],
                cwd=_REPO_ROOT,
                env=override_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            procs.append(override_proc)

            unittest_proc = subprocess.Popen(
                [sys.executable, "-c", unittest_probe],
                cwd=_REPO_ROOT,
                env=unittest_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            procs.append(unittest_proc)

            unittest_out, unittest_err = unittest_proc.communicate(
                timeout=max(0.1, unittest_budget - (time.monotonic() - t0))
            )
            override_out, override_err = override_proc.communicate(
                timeout=max(0.1, override_budget - (time.monotonic() - t0))
            )
            fallback_out, fallback_err = fallback_proc.communicate(
                timeout=max(0.1, fallback_budget - (time.monotonic() - t0))
            )
            fallback_elapsed = time.monotonic() - t0
        finally:
            for proc in procs:
                if proc.poll() is None:
                    proc.kill()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        pass

        fallback_combined = fallback_out + fallback_err
        assert fallback_proc.returncode == 0, fallback_combined
        assert "2 passed" in fallback_out, fallback_combined
        assert (
            fallback_elapsed < fallback_budget
        ), f"fallback pytest took {fallback_elapsed:.2f}s"
        assert "waiting for a test-suite slot" not in fallback_combined
        assert "timed out waiting for test-suite slot" not in fallback_combined

        override_combined = override_out + override_err
        assert override_proc.returncode == 0, override_combined
        assert "1 passed" in override_out, override_combined
        assert "waiting for a test-suite slot" not in override_combined

        assert unittest_proc.returncode == 0, unittest_out + unittest_err
        payload = json.loads(unittest_out.strip().splitlines()[-1])
        assert payload["conftest_loaded"] is False
        assert payload["slot_acquired"] is True
        assert payload["waited_seconds"] < 1.0
        assert payload["lock_dir"]
        assert payload["lock_dir"] != str(ambient_dir)
    finally:
        for handle in handles:
            handle.release()

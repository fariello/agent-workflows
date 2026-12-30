"""Behavioral regression tests for AW_HOME notification sandbox isolation (IPD 45kas-kab59, backlog 76zud-raf26).

Guards that:
1. Root conftest.py scrubs all eight AW_NOTIFY_* environment variables at import and around
   every test, stops any loaded Telegram receiver singleton, and deletes notification state
   (notify.json, .notify.json.tmp.*, notify/) from _AW_TEST_SANDBOX on teardown while
   preserving AW_SUITE_LOCK_DIR (0o700 on POSIX), config/, and projects/.
2. Running tests/test_notify_telegram.py::test_end_to_end_scripted_run strictly before
   tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd::test_tool_identity_item_failure_agy
   in a single serial pytest worker leaves no notify.json in _AW_TEST_SANDBOX and triggers
   zero outbound non-loopback HTTPS requests (including api.telegram.org).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import textwrap

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[1]

_NOTIFY_ENV_KEYS = (
    "AW_NOTIFY_WEBHOOK_URL",
    "AW_NOTIFY_COMMAND",
    "AW_NOTIFY_TELEGRAM_BASE_URL",
    "AW_NOTIFY_TELEGRAM_POLL_TIMEOUT",
    "AW_NOTIFY_TELEGRAM_TOKEN",
    "AW_NOTIFY_TELEGRAM_USER_ID",
    "AW_NOTIFY_TELEGRAM_CHAT_ID",
    "AW_NOTIFY_TELEGRAM_MODE",
)


def _clean_subprocess_env(extra_pythonpath: Path | None = None) -> dict[str, str]:
    """Build a clean environment for a child pytest process using this repo's root conftest."""
    env = dict(os.environ)
    for key in (
        "PYTEST_ADDOPTS",
        "PYTEST_XDIST_WORKER",
        "PYTEST_XDIST_TESTRUNUID",
        "AW_HOME",
        "AW_SUITE_LOCK_DIR",
        "AW_TEST_TIER",
        "AW_CORE_BUDGET_ENFORCE",
    ):
        env.pop(key, None)
    for key in _NOTIFY_ENV_KEYS:
        env.pop(key, None)
    parts = [str(_REPO_ROOT)]
    if extra_pythonpath is not None:
        parts.insert(0, str(extra_pythonpath))
    existing_pp = env.get("PYTHONPATH", "")
    if existing_pp:
        parts.append(existing_pp)
    env["PYTHONPATH"] = os.pathsep.join(parts)
    return env


@pytest.mark.core
def test_conftest_restore_home_sandbox_scrubs_notify_state_and_env(
    tmp_path: Path,
) -> None:
    """Root conftest scrubs all 8 AW_NOTIFY_* vars, stops _CURRENT_RECEIVER, and removes
    notify.json / .notify.json.tmp.* / notify/ between consecutive tests while preserving
    AW_SUITE_LOCK_DIR (0o700 on POSIX), config/, and projects/.
    """
    summary_path = tmp_path / "sandbox_probe_summary.json"
    probe_module = tmp_path / "test_notify_sandbox_probe.py"
    probe_module.write_text(
        textwrap.dedent(
            f"""\
            import json
            import os
            from pathlib import Path
            import stat

            from agent_workflows.notify import telegram as notify_telegram

            NOTIFY_ENV_KEYS = {list(_NOTIFY_ENV_KEYS)!r}
            SUMMARY_PATH = Path({str(summary_path)!r})
            _ORDER = []
            _RECEIVER_STOPPED = []


            class _DummyReceiver:
                def stop(self, timeout: float = 45.0) -> None:
                    _RECEIVER_STOPPED.append(timeout)


            def test_01_pollute_aw_home_and_notify_env() -> None:
                _ORDER.append("test_01")
                # Ambient AW_NOTIFY_* values injected into child env must be scrubbed on startup.
                for key in NOTIFY_ENV_KEYS:
                    assert key not in os.environ, f"ambient {{key}} was not scrubbed at startup"

                aw_home = Path(os.environ["AW_HOME"])
                (aw_home / "notify.json").write_text(
                    json.dumps(
                        {{
                            "telegram": {{
                                "enabled": True,
                                "token": "123456:FAKE_LEAK_TOKEN",
                                "chat_id": "111",
                                "user_id": "111",
                                "mode": "full",
                            }}
                        }}
                    ),
                    encoding="utf-8",
                )
                (aw_home / ".notify.json.tmp.test").write_text("stale tmp", encoding="utf-8")
                notify_dir = aw_home / "notify"
                notify_dir.mkdir(parents=True, exist_ok=True)
                (notify_dir / "registry.json").write_text(
                    json.dumps({{"routes": {{"telegram": {{"1": {{"question_id": "q1"}}}}}}}}),
                    encoding="utf-8",
                )

                # Non-notify sandbox directories must survive teardown undisturbed.
                (aw_home / "config").mkdir(parents=True, exist_ok=True)
                (aw_home / "config" / "keep.txt").write_text("keep-config", encoding="utf-8")
                (aw_home / "projects").mkdir(parents=True, exist_ok=True)
                (aw_home / "projects" / "keep.txt").write_text("keep-projects", encoding="utf-8")

                # Pollute all eight AW_NOTIFY_* environment variables directly without cleanup.
                for idx, key in enumerate(NOTIFY_ENV_KEYS):
                    os.environ[key] = f"leaked-{{idx}}"

                # Register a live receiver singleton that must be stopped and cleared on teardown.
                notify_telegram._CURRENT_RECEIVER = _DummyReceiver()  # type: ignore[assignment]


            def test_02_next_test_sees_clean_sandbox_and_env() -> None:
                _ORDER.append("test_02")
                aw_home = Path(os.environ["AW_HOME"])
                assert not (aw_home / "notify.json").exists(), "notify.json leaked across tests"
                assert not (aw_home / ".notify.json.tmp.test").exists(), (
                    ".notify.json.tmp.* leaked across tests"
                )
                assert not (aw_home / "notify").exists(), "notify/ directory leaked across tests"

                for key in NOTIFY_ENV_KEYS:
                    assert key not in os.environ, f"{{key}} leaked across tests"

                assert notify_telegram._CURRENT_RECEIVER is None, (
                    "_CURRENT_RECEIVER was not cleared on teardown"
                )
                assert len(_RECEIVER_STOPPED) == 1, (
                    f"Expected _CURRENT_RECEIVER.stop() once, got {{_RECEIVER_STOPPED!r}}"
                )

                lock_dir = Path(os.environ["AW_SUITE_LOCK_DIR"])
                assert lock_dir.is_dir(), "AW_SUITE_LOCK_DIR was removed"
                if os.name != "nt":
                    mode = stat.S_IMODE(lock_dir.stat().st_mode)
                    assert mode == 0o700, f"Expected suite-locks mode 0o700, got {{oct(mode)}}"

                assert (aw_home / "config" / "keep.txt").read_text(encoding="utf-8") == "keep-config"
                assert (aw_home / "projects" / "keep.txt").read_text(encoding="utf-8") == "keep-projects"

                SUMMARY_PATH.write_text(
                    json.dumps(
                        {{
                            "order": _ORDER,
                            "receiver_stopped": _RECEIVER_STOPPED,
                            "lock_dir_exists": lock_dir.is_dir(),
                        }}
                    ),
                    encoding="utf-8",
                )
            """
        ),
        encoding="utf-8",
    )

    env = _clean_subprocess_env()
    # Inject ambient AW_NOTIFY_* values into the child process to prove import-time scrubbing too.
    for idx, key in enumerate(_NOTIFY_ENV_KEYS):
        env[key] = f"ambient-shell-{idx}"

    resolved_tmp = tmp_path.resolve()
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-c",
            str(_REPO_ROOT / "pyproject.toml"),
            "--rootdir",
            str(resolved_tmp),
            "--confcutdir",
            str(resolved_tmp),
            "-o",
            "addopts=",
            "-p",
            "conftest",
            "-p",
            "no:xdist",
            "-p",
            "no:randomly",
            "-p",
            "no:cacheprovider",
            "-v",
            str(probe_module.resolve()),
        ],
        cwd=resolved_tmp,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0, (
        f"Subprocess sandbox probe failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    assert summary_path.is_file(), f"Probe did not write summary:\n{proc.stdout}"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["order"] == ["test_01", "test_02"]
    assert summary["receiver_stopped"] == [2.0]
    assert summary["lock_dir_exists"] is True


def test_telegram_e2e_before_fixfirst_makes_no_non_loopback_https_calls(
    tmp_path: Path,
) -> None:
    """Running test_notify_telegram::test_end_to_end_scripted_run strictly before
    test_fixfirst_end_to_end::TestFixFirstEndToEnd::test_tool_identity_item_failure_agy
    in a single serial pytest worker leaves no notify.json in _AW_TEST_SANDBOX and makes
    zero non-loopback HTTPS requests.
    """
    report_path = tmp_path / "sequential_spy_report.json"
    plugin_path = tmp_path / "aw_notify_order_spy.py"
    plugin_path.write_text(
        textwrap.dedent(
            f"""\
            import http.client
            import json
            from pathlib import Path
            import urllib.parse
            import urllib.request

            import pytest

            REPORT_PATH = Path({str(report_path)!r})
            _LOOPBACK_HOSTS = {{"127.0.0.1", "::1", "localhost"}}
            _ORDER = []
            _DURATIONS = {{}}
            _SANDBOX_NOTIFY_AFTER_CALL = {{}}
            _NON_LOOPBACK_CALLS = []

            _ORIG_OPEN = urllib.request.OpenerDirector.open
            _ORIG_HTTPS_CONNECT = http.client.HTTPSConnection.connect


            def _guarded_open(self, fullurl, data=None, timeout=None):
                url = fullurl.full_url if hasattr(fullurl, "full_url") else str(fullurl)
                host = (urllib.parse.urlsplit(url).hostname or "").lower()
                if host and host not in _LOOPBACK_HOSTS:
                    _NON_LOOPBACK_CALLS.append({{"kind": "urllib.open", "host": host, "url": url}})
                    raise AssertionError(f"Blocked outbound non-loopback urllib request to {{host}} ({{url}})")
                if timeout is None:
                    return _ORIG_OPEN(self, fullurl, data)
                return _ORIG_OPEN(self, fullurl, data, timeout)


            def _guarded_https_connect(self):
                host = (getattr(self, "host", "") or "").lower()
                if host and host not in _LOOPBACK_HOSTS:
                    _NON_LOOPBACK_CALLS.append({{"kind": "https.connect", "host": host}})
                    raise AssertionError(f"Blocked outbound non-loopback HTTPS connection to {{host}}")
                return _ORIG_HTTPS_CONNECT(self)


            def pytest_sessionstart(session):
                urllib.request.OpenerDirector.open = _guarded_open
                http.client.HTTPSConnection.connect = _guarded_https_connect


            @pytest.hookimpl(hookwrapper=True)
            def pytest_collection_modifyitems(config, items):
                yield
                # Run test_notify_telegram strictly before test_fixfirst_end_to_end even when
                # conftest.py front-loads slow_allowlist.txt entries.
                items.sort(
                    key=lambda item: (
                        0 if "test_notify_telegram.py" in item.nodeid else 1,
                        item.nodeid,
                    )
                )


            @pytest.hookimpl(hookwrapper=True)
            def pytest_runtest_call(item):
                _ORDER.append(item.nodeid)
                yield
                import conftest as root_conftest

                sandbox = Path(root_conftest._AW_TEST_SANDBOX)
                _SANDBOX_NOTIFY_AFTER_CALL[item.nodeid] = (sandbox / "notify.json").exists()


            def pytest_runtest_logreport(report):
                if report.when == "call":
                    _DURATIONS[report.nodeid] = round(report.duration, 4)


            def pytest_sessionfinish(session, exitstatus):
                urllib.request.OpenerDirector.open = _ORIG_OPEN
                http.client.HTTPSConnection.connect = _ORIG_HTTPS_CONNECT
                REPORT_PATH.write_text(
                    json.dumps(
                        {{
                            "order": _ORDER,
                            "durations": _DURATIONS,
                            "sandbox_notify_after_call": _SANDBOX_NOTIFY_AFTER_CALL,
                            "non_loopback_calls": _NON_LOOPBACK_CALLS,
                            "exitstatus": int(exitstatus),
                        }},
                        indent=2,
                    ),
                    encoding="utf-8",
                )
            """
        ),
        encoding="utf-8",
    )

    tg_node = "tests/test_notify_telegram.py::test_end_to_end_scripted_run"
    ff_node = (
        "tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd::"
        "test_tool_identity_item_failure_agy"
    )
    env = _clean_subprocess_env(extra_pythonpath=tmp_path)

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-c",
            str(_REPO_ROOT / "pyproject.toml"),
            "--rootdir",
            str(_REPO_ROOT),
            "-o",
            "addopts=",
            "-p",
            "no:xdist",
            "-p",
            "no:randomly",
            "-p",
            "no:cacheprovider",
            "-p",
            "aw_notify_order_spy",
            "-v",
            "--durations=0",
            tg_node,
            ff_node,
        ],
        cwd=_REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert proc.returncode == 0, (
        f"Sequential telegram->fixfirst subprocess failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    assert report_path.is_file(), f"Spy plugin did not write report:\n{proc.stdout}"
    report = json.loads(report_path.read_text(encoding="utf-8"))

    order: list[str] = report["order"]
    assert len(order) >= 2, f"Expected at least 2 executed tests, got {order!r}"
    tg_indices = [
        i for i, nid in enumerate(order) if "test_end_to_end_scripted_run" in nid
    ]
    ff_indices = [
        i for i, nid in enumerate(order) if "test_tool_identity_item_failure_agy" in nid
    ]
    assert tg_indices, f"test_end_to_end_scripted_run did not run: {order!r}"
    assert ff_indices, f"test_tool_identity_item_failure_agy did not run: {order!r}"
    assert max(tg_indices) < min(ff_indices), (
        f"Expected test_end_to_end_scripted_run strictly before "
        f"test_tool_identity_item_failure_agy, got order={order!r}"
    )

    # Verify test_end_to_end_scripted_run wrote zero notify.json into _AW_TEST_SANDBOX
    # (checked immediately after the test call, before conftest teardown runs).
    sandbox_after = report["sandbox_notify_after_call"]
    for idx in tg_indices:
        nid = order[idx]
        assert (
            sandbox_after.get(nid) is False
        ), f"{nid} wrote notify.json into shared _AW_TEST_SANDBOX"

    assert (
        report["non_loopback_calls"] == []
    ), f"Observed outbound non-loopback network calls: {report['non_loopback_calls']!r}"
    ff_duration = report["durations"][order[ff_indices[0]]]
    print(
        f"[sandbox-isolation] order={order} "
        f"fixfirst_call_duration={ff_duration:.4f}s "
        f"non_loopback_calls={report['non_loopback_calls']}"
    )

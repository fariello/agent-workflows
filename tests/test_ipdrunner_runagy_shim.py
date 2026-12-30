#!/usr/bin/env python3

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import host_sandbox_profile, render_stream, runner_shared
from agent_workflows.runners import agy as agy_runner
from tests import support
from tests.record_builder import RecordBuilder
from tests.support import REPO_ROOT

driver = support.load_module(
    "ipdrunner_runagy_shim_under_test",
    REPO_ROOT / "tools" / "ipdrunner" / "runagy.py",
)


class AgyEventRenderTests(unittest.TestCase):
    """Renderer assertions for `render_agy_event`, driven through the `runagy.py` re-export shim.

    This module drives the runner through the tools/ipdrunner/runagy.py shim on purpose.
    """

    def setUp(self):
        self.pal = driver.Palette(True)
        # streamfmt (78jim-foc28) E-06/E-11: the payload column, DERIVED from the shared prefix table
        # rather than a hand-counted literal, so a pad change does not require editing this file.
        self.pad = render_stream.event_prefix_pad(True)

    def test_render_init(self):
        line = json.dumps(
            {
                "event": "init",
                "conversation_id": "conv-12345678-abcd",
                "init": {"model": "gemini-3.7-flash-high"},
            }
        )
        rendered = driver.render_agy_event(line, self.pal)
        self.assertIsNotNone(rendered)
        self.assertIn("Initialized Antigravity (gemini-3.7-flash-high)", rendered)
        self.assertIn("conv-123", rendered)

    def test_render_result_success(self):
        line = json.dumps(
            {
                "event": "result",
                "result": {
                    "status": "SUCCESS",
                    "conversation_id": "conv-12345678-abcd",
                    "response": "Done!",
                },
            }
        )
        rendered = driver.render_agy_event(line, self.pal)
        self.assertIsNotNone(rendered)
        self.assertIn("Antigravity turn finished: SUCCESS", rendered)

    def test_render_result_failure(self):
        line = json.dumps(
            {
                "event": "result",
                "result": {
                    "status": "ERROR",
                    "error": "Timeout expired",
                    "conversation_id": "conv-12345678-abcd",
                },
            }
        )
        rendered = driver.render_agy_event(line, self.pal)
        self.assertIsNotNone(rendered)
        self.assertIn("Antigravity turn failed: Timeout expired", rendered)

    def test_render_tool_step_active_and_done(self):
        active_line = json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "step_index": 3,
                    "state": "ACTIVE",
                    "step_type": "tool",
                    "tool_info": {
                        "name": "run_command",
                        "parameters": {"CommandLine": "pytest tests/ -v"},
                    },
                },
            }
        )
        active_rendered = driver.render_agy_event(active_line, self.pal)
        # ACTIVE events are suppressed to prevent double output in live streams
        self.assertIsNone(active_rendered)

        done_line = json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "step_index": 3,
                    "state": "DONE",
                    "step_type": "tool",
                    "duration_seconds": 1.25,
                    "tool_info": {
                        "name": "run_command",
                        "parameters": {"CommandLine": "pytest tests/ -v"},
                    },
                },
            }
        )
        done_rendered = driver.render_agy_event(done_line, self.pal)
        self.assertIsNotNone(done_rendered)
        # `duration_seconds` is AGY-ONLY (the oc stream has no per-tool duration) and E-06 preserves
        # it deliberately; it is not something the shared format replaced.
        self.assertIn("1.25s", done_rendered)
        self.assertNotIn("run_command", done_rendered)
        self.assertIn("pytest tests/ -v", done_rendered)
        plain_done = render_stream._strip_ansi(done_rendered)
        self.assertTrue(
            plain_done.startswith(render_stream.EVENT_PREFIXES["bash"].ljust(self.pad)),
            plain_done,
        )

    def test_the_old_two_argument_call_signature_still_works(self):
        """E-06: the new parameters are KEYWORD-ONLY WITH DEFAULTS.

        `runagy.py` re-exports every module attribute, so operator code calling
        `render_agy_event(line, pal)` positionally must keep working unchanged.
        """
        line = json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "tool",
                    "tool_info": {
                        "name": "run_command",
                        "parameters": {"CommandLine": "ls"},
                    },
                },
            }
        )
        rendered = driver.render_agy_event(line, self.pal)
        self.assertIsNotNone(rendered)
        self.assertIn("ls", rendered)

    def test_a_target_file_renders_repo_relative_not_as_a_bare_basename(self):
        """E-06: `Path(...).name` used to discard the directory entirely."""
        line = json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "tool",
                    "tool_info": {
                        "name": "write_to_file",
                        "parameters": {"TargetFile": "/repo/agent_workflows/x.py"},
                    },
                },
            }
        )
        rendered = driver.render_agy_event(line, self.pal, repo_root="/repo")
        self.assertIsNotNone(rendered)
        plain = render_stream._strip_ansi(rendered)
        self.assertIn("agent_workflows/x.py", plain)
        self.assertTrue(
            plain.startswith(render_stream.EVENT_PREFIXES["write"].ljust(self.pad)),
            plain,
        )

    def test_a_read_is_suppressed_at_the_default_tier_and_shown_at_v(self):
        """E-06: the same tier rule the oc renderer applies, for the same reason."""
        line = json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "tool",
                    "tool_info": {
                        "name": "view_file",
                        "parameters": {"AbsolutePath": "/repo/a/c.py"},
                    },
                },
            }
        )
        self.assertIsNone(driver.render_agy_event(line, self.pal, repo_root="/repo"))
        shown = driver.render_agy_event(line, self.pal, repo_root="/repo", verbosity=1)
        self.assertIsNotNone(shown)
        plain = render_stream._strip_ansi(shown)
        self.assertIn("a/c.py", plain)
        self.assertTrue(
            plain.startswith(render_stream.EVENT_PREFIXES["read"].ljust(self.pad)),
            plain,
        )

    def test_an_agy_edit_line_carries_no_diff_stats_because_the_host_emits_none(self):
        """E-06: what is NOT reachable here, asserted rather than merely claimed.

        The agy schema has NO `filediff` and no additions/deletions anywhere, so an agy edit line
        cannot carry `(+A, -D)`. Pinning the ABSENCE stops a future author from "restoring parity"
        by inventing numbers the host never sent.
        """
        line = json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "tool",
                    "tool_info": {
                        "name": "replace_file_content",
                        "parameters": {"TargetFile": "/repo/a.py"},
                    },
                },
            }
        )
        rendered = driver.render_agy_event(line, self.pal, repo_root="/repo")
        self.assertIsNotNone(rendered)
        plain = render_stream._strip_ansi(rendered)
        self.assertTrue(
            plain.startswith(render_stream.EVENT_PREFIXES["edit"].ljust(self.pad)),
            plain,
        )
        self.assertNotIn("(+", plain)
        self.assertNotIn("-0)", plain)

    def test_edit_file_and_write_file_with_path_render_shared_prefix(self):
        """Path parameter renders with prefix and omits bare tool name."""
        edit_line = json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "tool",
                    "duration_seconds": 1.25,
                    "tool_info": {
                        "name": "edit_file",
                        "parameters": {
                            "Path": "/repo/agent_workflows/core.py",
                            "Target": "a",
                            "Replacement": "b",
                        },
                    },
                },
            }
        )
        rendered_edit = driver.render_agy_event(edit_line, self.pal, repo_root="/repo")
        self.assertIsNotNone(rendered_edit)
        plain_edit = render_stream._strip_ansi(rendered_edit)
        self.assertTrue(
            plain_edit.startswith(render_stream.EVENT_PREFIXES["edit"].ljust(self.pad)),
            plain_edit,
        )
        self.assertIn("agent_workflows/core.py", plain_edit)
        self.assertNotIn("edit_file", plain_edit)

        write_line = json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "tool",
                    "duration_seconds": 0.45,
                    "tool_info": {
                        "name": "write_file",
                        "parameters": {
                            "Path": "/repo/tests/test_new.py",
                            "Content": "pass\n",
                        },
                    },
                },
            }
        )
        rendered_write = driver.render_agy_event(
            write_line, self.pal, repo_root="/repo"
        )
        self.assertIsNotNone(rendered_write)
        plain_write = render_stream._strip_ansi(rendered_write)
        self.assertTrue(
            plain_write.startswith(
                render_stream.EVENT_PREFIXES["write"].ljust(self.pad)
            ),
            plain_write,
        )
        self.assertIn("tests/test_new.py", plain_write)
        self.assertNotIn("write_file", plain_write)

    def test_the_subagent_line_uses_the_shared_prefix(self):
        line = json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "subagent",
                    "subagent_info": {"subagents": ["a", "b"]},
                },
            }
        )
        rendered = driver.render_agy_event(line, self.pal)
        self.assertIsNotNone(rendered)
        plain = render_stream._strip_ansi(rendered)
        self.assertEqual(
            plain,
            render_stream.EVENT_PREFIXES["child"].ljust(self.pad) + "2 children done",
        )


class AgyParserAndDiscoveryTests(unittest.TestCase):
    def test_read_deps_and_set(self):
        # Rule 3: driver._read_id/_read_set/_read_order parse legacy inline bullet metadata.
        text = (
            "# IPD: Auth flow\n\n"
            "- Date: 2026-08-24\n"
            "- Kind: child\n"
            "- Status: to-review\n"
            '- Set: "authset" (Authentication flow)\n'
            "- Order: 2\n"
            "- Id: a1b2c3\n"
            "- Dependencies: [dep001, dep002]\n"
        )
        self.assertEqual(driver._read_id(text), "a1b2c3")
        self.assertEqual(driver._read_set(text), "authset")
        self.assertEqual(driver._read_order(text), 2)
        # 51fif-tog19 / 38suy-hoj73 E-04: _read_status was dropped because neither runner host exposes it;
        # permissive status reading is owned by artifact_meta.read_loose_status and tested in tests/test_artifact_meta_legacy.py and tests/test_front_matter_loose_whitespace.py.
        # Legacy Dependencies: parsing was retired by 72bb113e7; Item-Dependencies parsing is covered in tests/.

    def test_dependency_status_execution_vs_review(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            rb = RecordBuilder(repo)
            approval = "2026-08-28, recorded via aw ipd set: status set to approved"
            rb.plan(
                id6="dep001",
                title="Demo self-finalize",
                author="test",
                when="2026-08-28",
                set="demo",
                order=1,
                slug="demo",
                status="reviewed",
                scope_paths="src/",
                readiness="go-pending-approval",
                disposition="pending",
            )
            rb.plan(
                id6="dep003",
                title="Demo self-finalize",
                author="test",
                when="2026-08-28",
                set="demo",
                order=1,
                slug="demo",
                status="executed",
                scope_paths="src/",
                readiness="go-pending-approval",
                disposition="executed",
            )
            rb.plan(
                id6="dep004",
                title="Demo self-finalize",
                author="test",
                when="2026-08-28",
                set="demo",
                order=1,
                slug="demo",
                status="approved",
                scope_paths="src/",
                approval=approval,
                readiness="go-pending-approval",
                disposition="pending",
            )

            state = {
                "repo": os.fspath(repo),
                "queue": [
                    {
                        "id6": "dep001",
                        "status": "reviewed",
                        "action": "review",
                    },
                    {
                        "id6": "dep002",
                        "status": "approved",
                        "action": "execute",
                    },
                    {
                        "id6": "dep003",
                        "status": "executed",
                        "action": "execute",
                    },
                    {
                        "id6": "dep004",
                        "status": "executed",
                        "action": "execute",
                    },
                ],
            }

            # Execution item depending on 'reviewed' plan -> blocked
            exec_item_1 = {
                "id6": "tgt001",
                "action": "execute",
                "dependencies": ["dep001"],
            }
            sat, missing = driver.dependency_status(exec_item_1, state)
            self.assertFalse(sat)
            self.assertEqual(missing, ["dep001"])

            # Execution item depending on 'executed' plan -> satisfied
            exec_item_3 = {
                "id6": "tgt003",
                "action": "execute",
                "dependencies": ["dep003"],
            }
            sat, missing = driver.dependency_status(exec_item_3, state)
            self.assertTrue(sat)
            self.assertEqual(missing, [])

            # Review item depending on 'reviewed' plan -> satisfied
            rev_item_1 = {
                "id6": "tgt004",
                "action": "review",
                "dependencies": ["dep001"],
            }
            sat, missing = driver.dependency_status(rev_item_1, state)
            self.assertTrue(sat)
            self.assertEqual(missing, [])

            # Disk-authority negative case: in-queue item whose run status is 'executed'
            # but whose file is still in pending/ does NOT satisfy an execute edge
            exec_item_4 = {
                "id6": "tgt005",
                "action": "execute",
                "dependencies": ["dep004"],
            }
            sat, missing = driver.dependency_status(exec_item_4, state)
            self.assertFalse(sat)
            self.assertEqual(missing, ["dep004"])

    def test_validate_manifest(self):
        valid = {
            "schema_version": 1,
            "plans": {
                "p00001": {
                    "file": ".aw/records/plans/pending/p1.ipd.md",
                    "set": "demo",
                    "dependencies": [],
                }
            },
            "sets": {"demo": {"order": ["p00001"]}},
        }
        driver.validate_manifest(valid)

        invalid_schema = dict(valid, schema_version=99)
        with self.assertRaises(driver.DriverError):
            driver.validate_manifest(invalid_schema)

        invalid_dep = {
            "schema_version": 1,
            "plans": {
                "p00001": {
                    "file": ".aw/records/plans/pending/p1.ipd.md",
                    "set": "demo",
                    "dependencies": ["nonexistent"],
                }
            },
            "sets": {"demo": {"order": ["p00001"]}},
        }
        with self.assertRaises(driver.DriverError):
            driver.validate_manifest(invalid_dep)

    def test_expand_selectors_all_finds_actionable_plans(self):
        manifest = {
            "schema_version": 1,
            "plans": {
                "p00001": {
                    "file": ".aw/records/plans/pending/p1.ipd.md",
                    "set": "demo",
                    "status": "approved",
                },
                "p00002": {
                    "file": ".aw/records/plans/executed/p2.ipd.md",
                    "set": "demo",
                    "status": "executed",
                },
            },
            "sets": {"demo": {"order": ["p00001", "p00002"]}},
        }
        expanded = driver.expand_selectors(manifest, ["all"])
        self.assertEqual(expanded, ["p00001"])

    def test_set_prefix_and_substring_expansion(self):
        manifest = {
            "schema_version": 1,
            "plans": {
                "p00001": {
                    "file": ".aw/records/plans/pending/20260824-authsystem-01-p00001-login.ipd.md",
                    "set": "authsystem",
                    "dependencies": [],
                }
            },
            "sets": {"authsystem": {"order": ["p00001"]}},
        }
        # Prefix match 'auth'
        self.assertEqual(driver.expand_selectors(manifest, ["auth"]), ["p00001"])
        # Substring match 'login'
        self.assertEqual(driver.expand_selectors(manifest, ["login"]), ["p00001"])


_AGY_MOCK_REPO_TEMPLATE: Path | None = None
_ORIG_DETECT_HOST_CAPABILITIES = host_sandbox_profile.detect_host_capabilities
_WORKER_HOST_CAPABILITIES_CACHE: dict[
    tuple[str, str | None], host_sandbox_profile.HostSandboxCapabilities
] = {}
_NON_QUEUE_SUBCOMMANDS = frozenset({"status", "report", "stop", "integrate", "audit"})
_OUTPUT_MODE_FLAGS = frozenset({"--quiet", "-q", "--raw", "--output-mode"})


def _cached_detect_host_capabilities(
    host: str,
    platform_name: str | None = None,
    *,
    kiro_registry: Any = None,
    kiro_version_runner: Any = None,
    now: Any = None,
) -> host_sandbox_profile.HostSandboxCapabilities:
    """Memoize real OS sandbox capability probes once per worker, returning a fresh copy."""
    if kiro_registry is not None or kiro_version_runner is not None or now is not None:
        return _ORIG_DETECT_HOST_CAPABILITIES(
            host,
            platform_name,
            kiro_registry=kiro_registry,
            kiro_version_runner=kiro_version_runner,
            now=now,
        )
    key = (host, platform_name)
    cached = _WORKER_HOST_CAPABILITIES_CACHE.get(key)
    if cached is None:
        cached = _ORIG_DETECT_HOST_CAPABILITIES(host, platform_name)
        _WORKER_HOST_CAPABILITIES_CACHE[key] = cached
    return host_sandbox_profile.HostSandboxCapabilities.from_dict(cached.to_dict())


def _reset_agy_mock_repo_template() -> None:
    global _AGY_MOCK_REPO_TEMPLATE
    _AGY_MOCK_REPO_TEMPLATE = None


def _get_agy_mock_repo_template() -> Path:
    """Build one per-worker committed base fixture repo on `clone_template_git_repo`."""
    global _AGY_MOCK_REPO_TEMPLATE
    if (
        _AGY_MOCK_REPO_TEMPLATE is not None
        and (_AGY_MOCK_REPO_TEMPLATE / ".git").is_dir()
    ):
        return _AGY_MOCK_REPO_TEMPLATE

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-runagy-shim-tpl-"))
    support.register_process_tempdir(tmp_root, reset=_reset_agy_mock_repo_template)
    tpl = support.clone_template_git_repo(tmp_root / "repo", with_commit=False)
    (tpl / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )

    from tests.test_ipd_lint import _CONFORMING_CHILD_BODY

    RecordBuilder(tpl).plan(
        id6="a1b2c3",
        title="Demo self-finalize",
        author="test",
        when="2026-08-28",
        set="demo",
        order=1,
        slug="demo",
        status="approved",
        highest_e_allocated="01",
        scope_paths=(
            "src/feature.py, "
            ".aw/records/plans/pending/20260828-demo-01-a1b2c3-demo.ipd.md"
        ),
        approval="2026-08-28, recorded via aw ipd set: status set to approved",
        readiness="go-pending-approval",
        disposition="pending",
        body=_CONFORMING_CHILD_BODY,
    )

    (tpl / "test_ok.py").write_text("def test_ok():\n    pass\n", encoding="utf-8")
    (tpl / "README.md").write_text("# Repo\n", encoding="utf-8")

    c_env = support.clean_git_env()
    subprocess.run(
        ["git", "add", "."], cwd=tpl, env=c_env, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-qm", "init"],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    _AGY_MOCK_REPO_TEMPLATE = tpl
    return tpl


class AgyExecutionLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        support.declare_execution_role(self)

    def _create_mock_repo(self, root: Path) -> Path:
        tpl = _get_agy_mock_repo_template()
        repo = root / "repo"
        repo.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            tpl,
            repo,
            symlinks=True,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
        )
        return repo

    def _subprocess_env(self, root: Path) -> dict[str, str]:
        env = dict(os.environ)
        env["AW_SUITE_LOCK_DIR"] = os.fspath(root / ".suite-locks")
        env["PYTHONPATH"] = os.fspath(REPO_ROOT)
        env.pop("AW_EXECUTION_ROLE", None)
        return env

    def _run_driver_inproc(self, argv: list[str], *, cwd: Path) -> support.RunResult:
        """Drive `driver.main(argv)` in-process through the `runagy.py` re-export shim."""
        effective_argv = list(argv)
        if (
            effective_argv
            and effective_argv[0] not in _NON_QUEUE_SUBCOMMANDS
            and not any(
                tok in _OUTPUT_MODE_FLAGS or tok.startswith("--output-mode=")
                for tok in effective_argv
            )
        ):
            effective_argv.append("--quiet")

        old_cwd = os.getcwd()
        old_env = dict(os.environ)
        old_argv = list(sys.argv)
        out = io.StringIO()
        err = io.StringIO()
        passing_suite = runner_shared.SuiteCheckResult(
            True, 0, "1 passed", "ok", os.fspath(cwd), 60.0, 0.1
        )
        try:
            os.environ["AW_NO_DRIVER_RESTART"] = "1"
            os.environ["PYTHONPATH"] = os.fspath(REPO_ROOT)
            os.environ.pop("AW_EXECUTION_ROLE", None)
            os.chdir(cwd)
            sys.argv = [os.fspath(Path(driver.__file__).resolve()), *effective_argv]
            with (
                support.inproc_pinned_cli(),
                mock.patch.object(
                    host_sandbox_profile,
                    "detect_host_capabilities",
                    _cached_detect_host_capabilities,
                ),
                mock.patch.object(
                    runner_shared,
                    "start_suite_baseline",
                    return_value=(
                        None,
                        runner_shared.suite_baseline_absent(
                            "disabled in unit fixture", base_commit=""
                        ),
                    ),
                ),
                mock.patch.object(
                    agy_runner,
                    "run_suite_check",
                    lambda *a, **k: passing_suite,
                ),
                contextlib.redirect_stdout(out),
                contextlib.redirect_stderr(err),
            ):
                try:
                    code: object = driver.main(list(effective_argv))
                except SystemExit as exc:
                    code = exc.code
                    if code is not None and not isinstance(code, int):
                        err.write(f"{code}\n")
        finally:
            try:
                os.chdir(old_cwd)
            except Exception:
                pass
            os.environ.clear()
            os.environ.update(old_env)
            sys.argv = old_argv

        if code is None:
            returncode = 0
        elif isinstance(code, int):
            returncode = int(code)
        else:
            returncode = 1
        return support.RunResult(
            argv=list(effective_argv),
            returncode=returncode,
            stdout=out.getvalue(),
            stderr=err.getvalue(),
        )

    def _write_fake_agy(self, root: Path, behavior: str = "normal") -> Path:
        from tests import support

        return support.make_fake_executable(
            root / "fake_agy",
            textwrap.dedent(
                f"""\
                #!/usr/bin/env python3
                import json, pathlib, re, sys, time

                args = sys.argv[1:]
                prompt = ""
                if "-p" in args:
                    prompt = args[args.index("-p") + 1]

                session = "conv-exec-1111"
                if "--conversation" in args:
                    session = args[args.index("--conversation") + 1]

                if "{behavior}" == "stall":
                    time.sleep(2.0)
                    sys.exit(0)

                if "Independent Rigorous Verification" in prompt:
                    verify_session = "conv-verify-9999"
                    print(json.dumps({{"event":"init","conversation_id":verify_session,"init":{{"model":"gemini-3.7-flash-high"}}}}))
                    print(json.dumps({{"event":"step_update","step_update":{{"step_index":1,"state":"DONE","step_type":"tool","tool_info":{{"name":"run_command","parameters":{{"CommandLine":"pytest"}}}}}}}}))
                    # Write verification outcome JSON
                    m = re.search(r"Verification Outcome JSON to write: `(.+?)`", prompt)
                    if m:
                        out_p = pathlib.Path(m.group(1).strip())
                        out_p.parent.mkdir(parents=True, exist_ok=True)
                        if "{behavior}" == "verify_blocked":
                            out_p.write_text(json.dumps({{"schema_version":1,"id6":"a1b2c3","verdict":"BLOCKED","summary":"Defects found"}}))
                        else:
                            out_p.write_text(json.dumps({{"schema_version":1,"id6":"a1b2c3","verdict":"VERIFIED","summary":"Clean audit","tests_run":["pytest"]}}))
                    print(json.dumps({{"event":"result","result":{{"status":"SUCCESS","conversation_id":verify_session,"response":"Verification done"}}}}))
                    sys.exit(0)
                elif prompt.startswith("/aw-plan-review"):
                    target_file = prompt.split()[-1]
                    p = pathlib.Path(target_file)
                    if not p.is_absolute():
                        p = pathlib.Path.cwd() / p
                    if p.is_file():
                        content = p.read_text()
                        content = content.replace("- Status: to-review", "- Status: reviewed")
                        content += "\\n- 2026-08-24 /plan-review (agy): APPROVE. Readiness: GO - PENDING HUMAN APPROVAL.\\n"
                        p.write_text(content)
                    print(json.dumps({{"event":"init","conversation_id":"conv-review-0000","init":{{"model":"gemini-3.7-flash-high"}}}}))
                    print(json.dumps({{"event":"result","result":{{"status":"SUCCESS","conversation_id":"conv-review-0000","response":"Review done"}}}}))
                    sys.exit(0)
                else:
                    print(json.dumps({{"event":"init","conversation_id":session,"init":{{"model":"gemini-3.7-flash-high"}}}}))
                    print(json.dumps({{"event":"step_update","step_update":{{"step_index":1,"state":"DONE","step_type":"tool","tool_info":{{"name":"run_command","parameters":{{"CommandLine":"touch feature.py"}}}}}}}}))
                    # Write execution outcome JSON and move plan to executed
                    m_out = re.search(r"Required JSON outcome: (.+)", prompt)
                    m_plan = re.search(r"Plan file at launch: (.+)", prompt)
                    if m_out:
                        out_p = pathlib.Path(m_out.group(1).strip())
                        out_p.parent.mkdir(parents=True, exist_ok=True)
                        out_p.write_text(json.dumps({{"schema_version":1,"id6":"a1b2c3","disposition":"executed","pushed":False}}))
                    if m_plan:
                        plan_p = pathlib.Path(m_plan.group(1).strip())
                        if plan_p.is_file():
                            import subprocess as _sp

                            lane_root = plan_p.parents[4]
                            feat = lane_root / "src" / "feature.py"
                            feat.parent.mkdir(parents=True, exist_ok=True)
                            feat.write_text("VALUE = 1\\n", encoding="utf-8")
                            txt = plan_p.read_text(encoding="utf-8")
                            txt = txt.replace("- [ ] E-01 ", "- [x] E-01 ")
                            txt = txt.replace(
                                "- Execution state: pending",
                                "- Execution state: performed",
                            )
                            txt = txt.replace("- [ ] V-01 ", "- [x] V-01 ")
                            txt = txt.replace(
                                "- Observed evidence:",
                                "- Observed evidence: verified at src/feature.py",
                            )
                            txt = txt.replace("- Result: pending", "- Result: pass")
                            plan_p.write_text(txt, encoding="utf-8")
                            _sp.run(
                                ["git", "add", "src/feature.py", str(plan_p)],
                                cwd=lane_root,
                                check=False,
                                stdout=_sp.DEVNULL,
                                stderr=_sp.DEVNULL,
                            )
                            _sp.run(
                                ["git", "commit", "-m", "work(a1b2c3): implement demo"],
                                cwd=lane_root,
                                check=False,
                                stdout=_sp.DEVNULL,
                                stderr=_sp.DEVNULL,
                            )
                    print(json.dumps({{"event":"result","result":{{"status":"SUCCESS","conversation_id":session,"response":"Execution complete"}}}}))
                    sys.exit(0)
                """
            ),
        )

    def test_runagy_two_turn_execution_with_clean_verification(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._create_mock_repo(root)
            fake_agy = self._write_fake_agy(root)

            # Start runagy in-process through the re-export shim
            result = self._run_driver_inproc(
                [
                    "start",
                    "a1b2c3",
                    "--repo",
                    os.fspath(repo),
                    "--agy",
                    os.fspath(fake_agy),
                ],
                cwd=repo,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

            # Locate run directory
            run_id = next(
                line.split(": ", 1)[1].split()[0]
                for line in result.stdout.splitlines()
                if line.startswith("Run ID:")
            )
            run_dir = repo / ".aw" / "records" / "runs" / run_id
            state_file = run_dir / "state.json"
            self.assertTrue(state_file.is_file())

            state = json.loads(state_file.read_text(encoding="utf-8"))
            self.assertEqual(len(state["queue"]), 1)
            item = state["queue"][0]
            self.assertEqual(item["status"], "executed")
            self.assertEqual(item["verification_status"], "verified")
            self.assertEqual(len(item["attempts"]), 1)

            # Confirm events.jsonl contains structured events
            events_file = run_dir / "events.jsonl"
            self.assertTrue(events_file.is_file())
            events = [
                json.loads(line)
                for line in events_file.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            event_types = [e["event"] for e in events]
            self.assertIn("run-created", event_types)
            self.assertIn("ipd-started", event_types)
            self.assertIn("ipd-finished", event_types)

            # Confirm both execution session log and verification session log exist
            exec_log = run_dir / "sessions" / "01-a1b2c3-attempt-1.jsonl"
            verify_log = run_dir / "sessions" / "01-a1b2c3-attempt-1-verify.jsonl"
            self.assertTrue(exec_log.is_file())
            self.assertTrue(verify_log.is_file())

            # Confirm clean session used for verification (different conv IDs)
            self.assertIn("conv-exec-1111", exec_log.read_text())
            self.assertIn("conv-verify-9999", verify_log.read_text())

    def test_default_start_subcommand_inference(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._create_mock_repo(root)
            fake_agy = self._write_fake_agy(root)

            # Invoke runagy without "start" subcommand (e.g. runagy a1b2c3 ...)
            result = subprocess.run(
                [
                    sys.executable,
                    os.fspath(Path(driver.__file__).resolve()),
                    "a1b2c3",
                    "--repo",
                    os.fspath(repo),
                    "--agy",
                    os.fspath(fake_agy),
                    "--prepare-only",
                ],
                cwd=repo,
                env=self._subprocess_env(root),
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Run ID:", result.stdout)

    def test_prepare_only_mode(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._create_mock_repo(root)

            result = self._run_driver_inproc(
                [
                    "start",
                    "a1b2c3",
                    "--repo",
                    os.fspath(repo),
                    "--prepare-only",
                ],
                cwd=repo,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Run order (1 item(s)): 01 a1b2c3", result.stdout)
            self.assertIn("Run ID:", result.stdout)

            run_id = next(
                line.split(": ", 1)[1].split()[0]
                for line in result.stdout.splitlines()
                if line.startswith("Run ID:")
            )
            run_dir = repo / ".aw" / "records" / "runs" / run_id
            state_file = run_dir / "state.json"
            self.assertTrue(state_file.is_file())
            state = json.loads(state_file.read_text(encoding="utf-8"))
            self.assertEqual(len(state["queue"]), 1)
            self.assertEqual(state["queue"][0]["status"], "queued")
            session_logs = list((run_dir / "sessions").glob("*.jsonl"))
            self.assertEqual(session_logs, [])

    def test_explicit_run_id(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._create_mock_repo(root)
            fake_agy = self._write_fake_agy(root)

            custom_id = "run-my-custom-2026"
            result = self._run_driver_inproc(
                [
                    "start",
                    "a1b2c3",
                    "--repo",
                    os.fspath(repo),
                    "--run-id",
                    custom_id,
                    "--agy",
                    os.fspath(fake_agy),
                ],
                cwd=repo,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            run_dir = repo / ".aw" / "records" / "runs" / custom_id
            self.assertTrue(run_dir.is_dir())

    def test_runagy_no_verify_skips_turn2(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._create_mock_repo(root)
            fake_agy = self._write_fake_agy(root)

            result = self._run_driver_inproc(
                [
                    "start",
                    "a1b2c3",
                    "--repo",
                    os.fspath(repo),
                    "--agy",
                    os.fspath(fake_agy),
                    "--no-verify",
                ],
                cwd=repo,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

            run_id = next(
                line.split(": ", 1)[1].split()[0]
                for line in result.stdout.splitlines()
                if line.startswith("Run ID:")
            )
            run_dir = repo / ".aw" / "records" / "runs" / run_id
            verify_log = run_dir / "sessions" / "01-a1b2c3-attempt-1-verify.jsonl"
            self.assertFalse(verify_log.exists())

    def test_verification_blocked_sets_status_fail_verify(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._create_mock_repo(root)
            fake_agy = self._write_fake_agy(root, behavior="verify_blocked")

            result = self._run_driver_inproc(
                [
                    "start",
                    "a1b2c3",
                    "--repo",
                    os.fspath(repo),
                    "--agy",
                    os.fspath(fake_agy),
                ],
                cwd=repo,
            )
            self.assertEqual(result.returncode, 1)

            run_id = next(
                line.split(": ", 1)[1].split()[0]
                for line in result.stdout.splitlines()
                if line.startswith("Run ID:")
            )
            run_dir = repo / ".aw" / "records" / "runs" / run_id
            state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["queue"][0]["status"], "fail-verify")
            self.assertEqual(state["queue"][0]["verification_status"], "blocked")

    def test_stall_timeout_and_resume_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._create_mock_repo(root)
            stall_agy = self._write_fake_agy(root, behavior="stall")
            sub_env = self._subprocess_env(root)

            # Start with 0.3s stall timeout so fake_agy (sleeping 2s) stalls; budget 0 exhausts immediately
            result = subprocess.run(
                [
                    sys.executable,
                    os.fspath(Path(driver.__file__).resolve()),
                    "start",
                    "a1b2c3",
                    "--repo",
                    os.fspath(repo),
                    "--agy",
                    os.fspath(stall_agy),
                    "--stall-timeout",
                    "0.3",
                    "--retry-budget",
                    "0",
                ],
                cwd=repo,
                env=sub_env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            self.assertEqual(result.returncode, 1)

            run_id = next(
                line.split(": ", 1)[1].split()[0]
                for line in result.stdout.splitlines()
                if line.startswith("Run ID:")
            )
            run_dir = repo / ".aw" / "records" / "runs" / run_id
            state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["queue"][0]["status"], "failed-safely")

            # Now switch agy to normal and resume with --retry-incomplete
            normal_agy = self._write_fake_agy(root, behavior="normal")
            resume_res = subprocess.run(
                [
                    sys.executable,
                    os.fspath(Path(driver.__file__).resolve()),
                    "resume",
                    run_id,
                    "--repo",
                    os.fspath(repo),
                    "--agy",
                    os.fspath(normal_agy),
                    "--retry-incomplete",
                    "--stall-timeout",
                    "10.0",
                ],
                cwd=repo,
                env=sub_env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            self.assertEqual(resume_res.returncode, 0, resume_res.stderr)
            res_state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(res_state["queue"][0]["status"], "executed")
            self.assertEqual(len(res_state["queue"][0]["attempts"]), 2)
            self.assertTrue(res_state["queue"][0]["attempts"][1]["recovery"])

    def test_runagy_status_and_report_commands(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = self._create_mock_repo(root)
            fake_agy = self._write_fake_agy(root)

            # Start run
            result = self._run_driver_inproc(
                [
                    "start",
                    "a1b2c3",
                    "--repo",
                    os.fspath(repo),
                    "--agy",
                    os.fspath(fake_agy),
                ],
                cwd=repo,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

            run_id = next(
                line.split(": ", 1)[1].split()[0]
                for line in result.stdout.splitlines()
                if line.startswith("Run ID:")
            )

            # Test status command (text)
            status_res = self._run_driver_inproc(
                [
                    "status",
                    run_id,
                    "--repo",
                    os.fspath(repo),
                ],
                cwd=repo,
            )
            self.assertEqual(status_res.returncode, 0)
            self.assertIn(run_id, status_res.stdout)
            self.assertIn("a1b2c3", status_res.stdout)

            # Test status command (json)
            status_json_res = self._run_driver_inproc(
                [
                    "status",
                    run_id,
                    "--repo",
                    os.fspath(repo),
                    "--json",
                ],
                cwd=repo,
            )
            self.assertEqual(status_json_res.returncode, 0)
            status_data = json.loads(status_json_res.stdout)
            self.assertEqual(status_data["run_id"], run_id)
            self.assertEqual(status_data["queue"][0]["id6"], "a1b2c3")

            # Test report command
            report_res = self._run_driver_inproc(
                [
                    "report",
                    run_id,
                    "--repo",
                    os.fspath(repo),
                ],
                cwd=repo,
            )
            self.assertEqual(report_res.returncode, 0)
            self.assertIn("execution-report.md", report_res.stdout)

    def test_continuation_hint_rendering(self):
        state = {
            "repo": "/my/repo",
            "run_id": "run-test-12345",
            "set_sessions": {
                "setA": "conv-setA-1111",
                "setB": "conv-setB-2222",
            },
            "queue": [{"status": "failed"}],
        }
        hint = driver.render_continuation_hint(state, Path("/tmp"))
        self.assertIn("conv-setA-1111", hint)
        self.assertIn("conv-setB-2222", hint)
        self.assertIn("aw agy run --session conv-setB-2222 <selector>", hint)
        self.assertIn("aw agy run resume --repo /my/repo run-test-12345", hint)
        self.assertNotIn("aw runs", hint)

    def test_continuation_hint_rendering_success(self):
        state = {
            "repo": "/my/repo",
            "run_id": "run-test-12345",
            "set_sessions": {
                "setA": "conv-setA-1111",
            },
            "queue": [{"status": "executed"}],
        }
        hint = driver.render_continuation_hint(state, Path("/tmp"))
        self.assertIn("conv-setA-1111", hint)
        self.assertIn("aw agy run --session conv-setA-1111 <selector>", hint)
        self.assertIn("aw runs run-test-12345", hint)
        self.assertNotIn("resume", hint)

    def test_concurrent_work_statement_in_prompts(self):
        with tempfile.TemporaryDirectory() as td:
            run_dir = Path(td)
            item = {"position": 1, "id6": "a1b2c3", "setid": "testset"}
            state = {"run_id": "run-test-12345"}
            exec_prompt = driver.build_prompt(
                item, state, run_dir, run_dir / "plan.md", recovery=False
            )
            verify_prompt = driver.build_verifier_prompt(
                item, state, run_dir, run_dir / "plan.md"
            )

        self.assertIn("## Concurrent Work", exec_prompt)
        self.assertIn("## Concurrent Work", verify_prompt)

        start_marker = "## Concurrent Work"
        end_marker = "Never discard their work."

        def extract_concurrent_block(prompt: str) -> str:
            start = prompt.index(start_marker)
            end = prompt.index(end_marker, start) + len(end_marker)
            return prompt[start:end]

        exec_block = extract_concurrent_block(exec_prompt)
        verify_block = extract_concurrent_block(verify_prompt)
        self.assertEqual(exec_block, verify_block)


if __name__ == "__main__":
    unittest.main()

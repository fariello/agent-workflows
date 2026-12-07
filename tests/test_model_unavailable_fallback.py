"""Behavioral tests for OpenCode R-6b launch-time model-unavailable fallback.

Exercises ``classify_model_unavailable`` and ``run_opencode`` in
``agent_workflows.runners.oc`` against executable fake ``opencode`` scripts
(no network, no real models, no source-inspection assertions).
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows.runners import oc as driver


def _write_fake_opencode(script_path: Path, calls_path: Path, plan: list[dict]) -> None:
    """Create an executable fake ``opencode`` script driven by a per-call JSON plan.

    Each entry in ``plan`` describes one ``opencode run`` invocation:
    ``{"exit_code": int, "stdout": list[str], "stderr": list[str]}``.
    Probe calls (``--version`` and ``debug config``) succeed without consuming
    a run entry.
    """
    plan_path = script_path.with_suffix(".plan.json")
    plan_path.write_text(json.dumps(plan), encoding="utf-8")

    body = f"""#!{sys.executable}
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
if args == ["--version"]:
    print("1.0.0")
    raise SystemExit(0)
if args[:2] == ["debug", "config"]:
    print("{{}}")
    raise SystemExit(0)

calls_file = Path({str(calls_path)!r})
plan_file = Path({str(plan_path)!r})
calls = json.loads(calls_file.read_text(encoding="utf-8")) if calls_file.exists() else []
idx = len(calls)
calls.append({{
    "argv": sys.argv,
    "aw_agent_model": os.environ.get("AW_AGENT_MODEL"),
}})
calls_file.write_text(json.dumps(calls), encoding="utf-8")

steps = json.loads(plan_file.read_text(encoding="utf-8"))
step = steps[idx] if idx < len(steps) else steps[-1]
for line in step.get("stdout", []):
    sys.stdout.write(line + "\\n")
sys.stdout.flush()
for line in step.get("stderr", []):
    sys.stderr.write(line + "\\n")
sys.stderr.flush()
raise SystemExit(int(step.get("exit_code", 0)))
"""
    script_path.write_text(body, encoding="utf-8")
    script_path.chmod(
        script_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
    )


def _make_run_fixture(
    root: Path,
    *,
    options: dict,
    action: str = "execute",
    id6: str = "63jod-top59",
    include_attempt: bool = True,
) -> tuple[dict, Path, dict, Path, Path]:
    run_dir = root / "run"
    for sub in ("sessions", "outcomes", "prompts", "logs"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    prompt_path = root / "prompt.txt"
    prompt_path.write_text("execute assigned plan", encoding="utf-8")
    plan_path = root / "plan.ipd.md"
    plan_path.write_text("# Plan\n", encoding="utf-8")
    item: dict = {
        "position": 1,
        "id6": id6,
        "setid": "rolefinish",
        "action": action,
        "status": "running",
    }
    if include_attempt:
        item["attempts"] = [{"attempt": 1, "started_at": "2026-12-07T00:00:00Z"}]
    state: dict = {
        "run_id": "run-test-r6b",
        "repo": str(root),
        "created_at": "2026-12-07T00:00:00Z",
        "updated_at": "2026-12-07T00:00:00Z",
        "selectors": ["rolefinish"],
        "session_id": None,
        "set_sessions": {},
        "session_turn_counts": {},
        "queue": [item],
        "options": {
            "output_mode": "quiet",
            "auto": True,
            "stall_timeout": 30,
            **options,
        },
    }
    return state, run_dir, item, plan_path, prompt_path


def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class ClassifyModelUnavailableTests(unittest.TestCase):
    """V-01: Behavioral coverage of ``classify_model_unavailable``."""

    def test_matches_structured_json_error_names_and_messages(self) -> None:
        cases = [
            (
                "ProviderModelNotFoundError",
                "Model not found: anthropic/claude-missing",
            ),
            (
                "ModelNotFoundError",
                "",
            ),
            (
                "ModelUnavailableError",
                "model temporarily unavailable on backend",
            ),
            (
                "APIError",
                "The model 'openai/gpt-99' does not exist",
            ),
            (
                "error",
                "Provider 'acme' not found",
            ),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for idx, (name, msg) in enumerate(cases):
                log_path = Path(tmp) / f"structured-{idx}.jsonl"
                ev = {
                    "type": "error",
                    "error": {"name": name, "data": {"message": msg}},
                }
                log_path.write_text(json.dumps(ev) + "\n", encoding="utf-8")
                matched, reason = driver.classify_model_unavailable(
                    log_path, "vendor/bad-model"
                )
                self.assertTrue(matched, f"expected match for {(name, msg)}")
                self.assertIn(name, reason)

    def test_matches_plain_text_cli_startup_errors_including_ansi(self) -> None:
        lines = [
            "Error: ProviderModelNotFoundError: anthropic/nope",
            "error: model not found: openai/missing",
            "fatal: unknown model 'bad/model'",
            "\x1b[31mError: model 'x/y' is not available\x1b[0m",
            "Error: provider custom-prov not found",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for idx, line in enumerate(lines):
                log_path = Path(tmp) / f"plain-{idx}.jsonl"
                log_path.write_text(line + "\n", encoding="utf-8")
                matched, reason = driver.classify_model_unavailable(
                    log_path, "vendor/bad-model"
                )
                self.assertTrue(matched, f"expected plain match for {line!r}")
                self.assertTrue(reason)
                self.assertNotIn("\x1b[", reason)

    def test_allows_step_start_without_completed_work(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "step-start-only.jsonl"
            log_path.write_text(
                "\n".join(
                    [
                        json.dumps({"type": "step_start", "sessionID": "ses_init"}),
                        json.dumps(
                            {
                                "type": "error",
                                "error": {
                                    "name": "ProviderModelNotFoundError",
                                    "data": {"message": "model not found"},
                                },
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            matched, reason = driver.classify_model_unavailable(log_path, "p/m")
            self.assertTrue(matched)
            self.assertIn("ProviderModelNotFoundError", reason)

    def test_rejects_mid_turn_failure_after_step_finish_or_completed_tool(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            step_log = Path(tmp) / "after-step.jsonl"
            step_log.write_text(
                "\n".join(
                    [
                        json.dumps({"type": "step_start", "sessionID": "ses_1"}),
                        json.dumps({"type": "step_finish", "sessionID": "ses_1"}),
                        json.dumps(
                            {
                                "type": "error",
                                "error": {
                                    "name": "ModelUnavailableError",
                                    "data": {"message": "model unavailable"},
                                },
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            self.assertEqual(
                driver.classify_model_unavailable(step_log, "p/m"), (False, "")
            )

            tool_log = Path(tmp) / "after-tool.jsonl"
            tool_log.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "type": "tool_use",
                                "part": {
                                    "tool": "read",
                                    "state": {"status": "completed"},
                                },
                            }
                        ),
                        json.dumps(
                            {
                                "type": "error",
                                "error": {
                                    "name": "ProviderModelNotFoundError",
                                    "data": {"message": "model not found"},
                                },
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            self.assertEqual(
                driver.classify_model_unavailable(tool_log, "p/m"), (False, "")
            )

    def test_rejects_unrelated_errors_empty_model_and_missing_logs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            unrelated_json = root / "rate-limit.jsonl"
            unrelated_json.write_text(
                json.dumps(
                    {
                        "type": "error",
                        "error": {
                            "name": "RateLimitError",
                            "data": {"message": "429 too many requests"},
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            self.assertEqual(
                driver.classify_model_unavailable(unrelated_json, "p/m"), (False, "")
            )

            unrelated_plain = root / "file-not-found.jsonl"
            unrelated_plain.write_text(
                "Error: file not found: README.md\n", encoding="utf-8"
            )
            self.assertEqual(
                driver.classify_model_unavailable(unrelated_plain, "p/m"), (False, "")
            )

            valid_err = root / "model-err.jsonl"
            valid_err.write_text(
                "Error: ProviderModelNotFoundError: bad\n", encoding="utf-8"
            )
            self.assertEqual(
                driver.classify_model_unavailable(valid_err, ""), (False, "")
            )
            self.assertEqual(
                driver.classify_model_unavailable(root / "does-not-exist.jsonl", "p/m"),
                (False, ""),
            )
            self.assertEqual(
                driver.classify_model_unavailable(root, "p/m"), (False, "")
            )


class RunOpencodeModelUnavailableFallbackTests(unittest.TestCase):
    """V-02 & V-03: End-to-end ``run_opencode`` fallback, warning, and durable record tests."""

    def test_verifier_unavailable_model_falls_back_to_executor_launch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_oc = root / "fake-opencode"
            calls_file = root / "calls.json"
            _write_fake_opencode(
                fake_oc,
                calls_file,
                [
                    {
                        "exit_code": 1,
                        "stdout": [
                            json.dumps(
                                {
                                    "type": "error",
                                    "error": {
                                        "name": "ProviderModelNotFoundError",
                                        "data": {
                                            "message": "Model not found: verify-prov/missing-model"
                                        },
                                    },
                                }
                            )
                        ],
                    },
                    {
                        "exit_code": 0,
                        "stdout": [
                            json.dumps(
                                {"type": "step_start", "sessionID": "ses_verify_fb"}
                            ),
                            json.dumps(
                                {"type": "step_finish", "sessionID": "ses_verify_fb"}
                            ),
                        ],
                    },
                ],
            )

            state, run_dir, item, plan_path, prompt_path = _make_run_fixture(
                root,
                options={
                    "opencode": str(fake_oc),
                    "model": "exec-prov/good-exec",
                    "variant": "medium",
                    "agent": "build",
                    "launch_profile": {
                        "applied": "exec-prof",
                        "requested": "exec-prof",
                        "provenance": {"model": "profile", "verify_with": "role-map"},
                    },
                    "verify_launch_profile": {
                        "applied": "verify-role-prof",
                        "requested": "verify-role-prof",
                        "provenance": {"model": "profile"},
                    },
                    "verify_model": "verify-prov/missing-model",
                    "verify_variant": "high",
                    "verify_agent": "review-agent",
                },
            )
            frozen_options_before = copy.deepcopy(state["options"])

            telemetry_contexts: list[dict] = []
            statusline_kwargs: list[dict] = []
            real_telemetry = driver.runner_shared.turn_telemetry
            real_statusline = driver.open_or_reuse_statusline

            def spy_telemetry(*args, **kwargs):
                telemetry_contexts.append(dict(kwargs.get("extra_context") or {}))
                return real_telemetry(*args, **kwargs)

            def spy_statusline(*args, **kwargs):
                statusline_kwargs.append(
                    {"model": kwargs.get("model"), "variant": kwargs.get("variant")}
                )
                return real_statusline(*args, **kwargs)

            stderr_buf = io.StringIO()
            with (
                mock.patch.object(
                    driver.runner_shared, "turn_telemetry", side_effect=spy_telemetry
                ),
                mock.patch.object(
                    driver, "open_or_reuse_statusline", side_effect=spy_statusline
                ),
                contextlib.redirect_stderr(stderr_buf),
            ):
                rc, session_id, log_path, argv = driver.run_opencode(
                    state,
                    run_dir,
                    item,
                    plan_path=plan_path,
                    prompt_path=prompt_path,
                    attempt_no=1,
                    fresh_session=True,
                    log_suffix="verify",
                    use_verifier_launch=True,
                )

            self.assertEqual(rc, 0)
            self.assertEqual(session_id, "ses_verify_fb")
            self.assertEqual(state["options"], frozen_options_before)

            calls = json.loads(calls_file.read_text(encoding="utf-8"))
            self.assertEqual(len(calls), 2)
            first_argv = calls[0]["argv"]
            second_argv = calls[1]["argv"]
            self.assertEqual(
                first_argv[first_argv.index("--model") + 1],
                "verify-prov/missing-model",
            )
            self.assertEqual(
                second_argv[second_argv.index("--model") + 1],
                "exec-prov/good-exec",
            )
            self.assertEqual(
                second_argv[second_argv.index("--variant") + 1],
                "medium",
            )
            self.assertEqual(
                second_argv[second_argv.index("--agent") + 1],
                "build",
            )
            self.assertEqual(calls[1]["aw_agent_model"], "exec-prov/good-exec")
            self.assertEqual(argv, second_argv)

            self.assertEqual(
                telemetry_contexts,
                [
                    {"model": "verify-prov/missing-model"},
                    {"model": "exec-prov/good-exec"},
                ],
            )
            self.assertEqual(
                statusline_kwargs,
                [
                    {"model": "verify-prov/missing-model", "variant": "high"},
                    {"model": "exec-prov/good-exec", "variant": "medium"},
                ],
            )

            # Preserved failed launch log and fresh fallback log.
            preserved_log = log_path.with_name(
                f"{log_path.stem}-model-unavailable{log_path.suffix}"
            )
            self.assertTrue(preserved_log.is_file())
            self.assertIn(
                "ProviderModelNotFoundError",
                preserved_log.read_text(encoding="utf-8"),
            )
            self.assertIn("ses_verify_fb", log_path.read_text(encoding="utf-8"))

            # Loud stderr warning naming id6, role, requested model, fallback target, reason.
            stderr_text = stderr_buf.getvalue()
            self.assertIn("63jod-top59", stderr_text)
            self.assertIn("verify", stderr_text)
            self.assertIn("verify-prov/missing-model", stderr_text)
            self.assertIn("exec-prov/good-exec", stderr_text)
            self.assertIn("ProviderModelNotFoundError", stderr_text)

            # Durable events.jsonl record.
            events = _read_jsonl(run_dir / "events.jsonl")
            fb_events = [
                ev for ev in events if ev.get("event") == "model-unavailable-fallback"
            ]
            self.assertEqual(len(fb_events), 1)
            ev = fb_events[0]
            self.assertTrue(ev.get("at"))
            self.assertEqual(ev["id6"], "63jod-top59")
            self.assertEqual(ev["attempt"], 1)
            self.assertEqual(ev["role"], "verify")
            self.assertEqual(ev["requested_model"], "verify-prov/missing-model")
            self.assertEqual(ev["fallback_model"], "exec-prov/good-exec")
            self.assertEqual(ev["fallback_source"], "executor-launch")
            self.assertIn("ProviderModelNotFoundError", ev["reason"])
            self.assertEqual(ev["initial_log"], str(preserved_log))

            # Durable state.json record on both state and active attempt.
            persisted = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(len(persisted["model_fallbacks"]), 1)
            self.assertEqual(
                persisted["model_fallbacks"][0]["fallback_source"], "executor-launch"
            )
            attempt_fbs = persisted["queue"][0]["attempts"][-1]["model_fallbacks"]
            self.assertEqual(len(attempt_fbs), 1)
            self.assertEqual(attempt_fbs[0]["fallback_model"], "exec-prov/good-exec")

    def test_executor_and_review_turns_fall_back_to_host_default_omitting_model_and_variant(
        self,
    ) -> None:
        scenarios = [
            (
                "execute",
                {"model": "exec-prov/bad-exec", "variant": "high", "agent": "coder"},
                [
                    "Error: model 'exec-prov/bad-exec' is not available",
                ],
                True,
            ),
            (
                "review",
                {
                    "model": "exec-prov/bad-review",
                    "variant": "low",
                    "review_effort": "max",
                    "agent": "reviewer",
                },
                [
                    json.dumps(
                        {
                            "type": "error",
                            "error": {
                                "name": "ModelNotFoundError",
                                "data": {
                                    "message": "unknown model exec-prov/bad-review"
                                },
                            },
                        }
                    )
                ],
                False,
            ),
        ]
        for action, extra_opts, first_output, is_stderr in scenarios:
            with self.subTest(action=action), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                fake_oc = root / "fake-opencode"
                calls_file = root / "calls.json"
                first_step = {
                    "exit_code": 1,
                    "stderr" if is_stderr else "stdout": first_output,
                }
                _write_fake_opencode(
                    fake_oc,
                    calls_file,
                    [
                        first_step,
                        {
                            "exit_code": 0,
                            "stdout": [
                                json.dumps(
                                    {
                                        "type": "step_start",
                                        "sessionID": "ses_default_ok",
                                    }
                                ),
                                json.dumps(
                                    {
                                        "type": "step_finish",
                                        "sessionID": "ses_default_ok",
                                    }
                                ),
                            ],
                        },
                    ],
                )
                state, run_dir, item, plan_path, prompt_path = _make_run_fixture(
                    root,
                    options={"opencode": str(fake_oc), **extra_opts},
                    action=action,
                )
                frozen_options_before = copy.deepcopy(state["options"])

                telemetry_contexts: list[dict] = []
                statusline_kwargs: list[dict] = []
                real_telemetry = driver.runner_shared.turn_telemetry
                real_statusline = driver.open_or_reuse_statusline

                def spy_telemetry(
                    *args,
                    _contexts=telemetry_contexts,
                    _real=real_telemetry,
                    **kwargs,
                ):
                    _contexts.append(dict(kwargs.get("extra_context") or {}))
                    return _real(*args, **kwargs)

                def spy_statusline(
                    *args,
                    _kwargs_list=statusline_kwargs,
                    _real=real_statusline,
                    **kwargs,
                ):
                    _kwargs_list.append(
                        {"model": kwargs.get("model"), "variant": kwargs.get("variant")}
                    )
                    return _real(*args, **kwargs)

                stderr_buf = io.StringIO()
                with (
                    mock.patch.dict(
                        os.environ, {"AW_AGENT_MODEL": "ambient/should-not-leak"}
                    ),
                    mock.patch.object(
                        driver.runner_shared,
                        "turn_telemetry",
                        side_effect=spy_telemetry,
                    ),
                    mock.patch.object(
                        driver, "open_or_reuse_statusline", side_effect=spy_statusline
                    ),
                    contextlib.redirect_stderr(stderr_buf),
                ):
                    rc, session_id, log_path, argv = driver.run_opencode(
                        state,
                        run_dir,
                        item,
                        plan_path=plan_path,
                        prompt_path=prompt_path,
                        attempt_no=1,
                    )

                self.assertEqual(rc, 0)
                self.assertEqual(session_id, "ses_default_ok")
                self.assertEqual(state["options"], frozen_options_before)

                calls = json.loads(calls_file.read_text(encoding="utf-8"))
                self.assertEqual(len(calls), 2)
                first_argv = calls[0]["argv"]
                second_argv = calls[1]["argv"]
                self.assertIn("--model", first_argv)
                self.assertIn("--variant", first_argv)
                if action == "review":
                    self.assertEqual(
                        first_argv[first_argv.index("--variant") + 1], "max"
                    )

                # Host-default fallback omits BOTH --model and --variant, even on review with review_effort.
                self.assertNotIn("--model", second_argv)
                self.assertNotIn("--variant", second_argv)
                self.assertIn("--agent", second_argv)
                self.assertEqual(
                    second_argv[second_argv.index("--agent") + 1],
                    extra_opts["agent"],
                )
                # Unavailable model and ambient AW_AGENT_MODEL must NOT leak into child env.
                self.assertIsNone(calls[1]["aw_agent_model"])
                self.assertEqual(argv, second_argv)

                # Telemetry and statusline reflect host-default (None) on fallback.
                self.assertEqual(telemetry_contexts[1], {"model": None})
                self.assertEqual(statusline_kwargs[1], {"model": None, "variant": None})

                # Warning and durable records.
                stderr_text = stderr_buf.getvalue()
                self.assertIn("63jod-top59", stderr_text)
                self.assertIn("execute", stderr_text)
                self.assertIn(extra_opts["model"], stderr_text)
                self.assertIn("host-default", stderr_text)

                events = _read_jsonl(run_dir / "events.jsonl")
                fb_events = [
                    ev
                    for ev in events
                    if ev.get("event") == "model-unavailable-fallback"
                ]
                self.assertEqual(len(fb_events), 1)
                self.assertIsNone(fb_events[0]["fallback_model"])
                self.assertEqual(fb_events[0]["fallback_source"], "host-default")
                self.assertEqual(fb_events[0]["role"], "execute")

                persisted = json.loads(
                    (run_dir / "state.json").read_text(encoding="utf-8")
                )
                self.assertEqual(len(persisted["model_fallbacks"]), 1)
                self.assertEqual(
                    len(persisted["queue"][0]["attempts"][-1]["model_fallbacks"]), 1
                )

                preserved_log = log_path.with_name(
                    f"{log_path.stem}-model-unavailable{log_path.suffix}"
                )
                self.assertTrue(preserved_log.is_file())

    def test_ordinary_nonzero_and_mid_turn_failure_do_not_fallback(self) -> None:
        cases = [
            (
                "ordinary-nonzero",
                [
                    json.dumps(
                        {
                            "type": "error",
                            "error": {
                                "name": "RateLimitError",
                                "data": {"message": "429 too many requests"},
                            },
                        }
                    )
                ],
                False,
            ),
            (
                "mid-turn-after-step-finish",
                [
                    json.dumps({"type": "step_start", "sessionID": "ses_mid"}),
                    json.dumps({"type": "step_finish", "sessionID": "ses_mid"}),
                    json.dumps(
                        {
                            "type": "error",
                            "error": {
                                "name": "ProviderModelNotFoundError",
                                "data": {"message": "model not found mid-turn"},
                            },
                        }
                    ),
                ],
                False,
            ),
            (
                "turn-bound-expiry",
                [
                    json.dumps(
                        {
                            "type": "error",
                            "error": {
                                "name": "ProviderModelNotFoundError",
                                "data": {"message": "model not found"},
                            },
                        }
                    )
                ],
                True,
            ),
        ]
        for label, stdout_lines, set_turn_bound in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                fake_oc = root / "fake-opencode"
                calls_file = root / "calls.json"
                _write_fake_opencode(
                    fake_oc,
                    calls_file,
                    [{"exit_code": 2, "stdout": stdout_lines}],
                )
                state, run_dir, item, plan_path, prompt_path = _make_run_fixture(
                    root,
                    options={"opencode": str(fake_oc), "model": "prov/some-model"},
                )
                if set_turn_bound:
                    item["turn_bound_expiry"] = {"reason": "max-turn-timeout"}

                stderr_buf = io.StringIO()
                with contextlib.redirect_stderr(stderr_buf):
                    rc, _sess, log_path, _argv = driver.run_opencode(
                        state,
                        run_dir,
                        item,
                        plan_path=plan_path,
                        prompt_path=prompt_path,
                        attempt_no=1,
                    )

                self.assertEqual(rc, 2)
                calls = json.loads(calls_file.read_text(encoding="utf-8"))
                self.assertEqual(len(calls), 1)
                self.assertEqual(stderr_buf.getvalue(), "")
                self.assertNotIn("model_fallbacks", state)
                fb_events = [
                    ev
                    for ev in _read_jsonl(run_dir / "events.jsonl")
                    if ev.get("event") == "model-unavailable-fallback"
                ]
                self.assertEqual(fb_events, [])
                preserved_log = log_path.with_name(
                    f"{log_path.stem}-model-unavailable{log_path.suffix}"
                )
                self.assertFalse(preserved_log.exists())

    def test_failing_fallback_caps_at_two_spawns_and_returns_fallback_exit_code(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_oc = root / "fake-opencode"
            calls_file = root / "calls.json"
            _write_fake_opencode(
                fake_oc,
                calls_file,
                [
                    {
                        "exit_code": 1,
                        "stdout": [
                            json.dumps(
                                {
                                    "type": "error",
                                    "error": {
                                        "name": "ProviderModelNotFoundError",
                                        "data": {"message": "first model missing"},
                                    },
                                }
                            )
                        ],
                    },
                    {
                        "exit_code": 7,
                        "stdout": [
                            json.dumps(
                                {
                                    "type": "error",
                                    "error": {
                                        "name": "ProviderModelNotFoundError",
                                        "data": {
                                            "message": "fallback model also missing"
                                        },
                                    },
                                }
                            )
                        ],
                    },
                    {
                        "exit_code": 0,
                        "stdout": [
                            json.dumps(
                                {"type": "step_finish", "sessionID": "ses_must_not_run"}
                            )
                        ],
                    },
                ],
            )
            state, run_dir, item, plan_path, prompt_path = _make_run_fixture(
                root,
                options={
                    "opencode": str(fake_oc),
                    "model": "exec-prov/bad-exec-too",
                    "verify_launch_profile": {
                        "applied": "verify-prof",
                        "requested": "verify-prof",
                        "provenance": {"model": "profile"},
                    },
                    "verify_model": "verify-prov/bad-verify",
                },
            )
            stderr_buf = io.StringIO()
            with contextlib.redirect_stderr(stderr_buf):
                rc, _sess, _log, _argv = driver.run_opencode(
                    state,
                    run_dir,
                    item,
                    plan_path=plan_path,
                    prompt_path=prompt_path,
                    attempt_no=1,
                    fresh_session=True,
                    log_suffix="verify",
                    use_verifier_launch=True,
                )

            self.assertEqual(rc, 7)
            calls = json.loads(calls_file.read_text(encoding="utf-8"))
            self.assertEqual(len(calls), 2)
            events = _read_jsonl(run_dir / "events.jsonl")
            fb_events = [
                ev for ev in events if ev.get("event") == "model-unavailable-fallback"
            ]
            self.assertEqual(len(fb_events), 1)

    def test_verifier_without_distinct_executor_model_falls_back_to_host_default(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_oc = root / "fake-opencode"
            calls_file = root / "calls.json"
            _write_fake_opencode(
                fake_oc,
                calls_file,
                [
                    {
                        "exit_code": 1,
                        "stderr": [
                            "Error: ProviderModelNotFoundError: shared-prov/missing"
                        ],
                    },
                    {
                        "exit_code": 0,
                        "stdout": [
                            json.dumps(
                                {"type": "step_finish", "sessionID": "ses_v_host_def"}
                            )
                        ],
                    },
                ],
            )
            state, run_dir, item, plan_path, prompt_path = _make_run_fixture(
                root,
                options={
                    "opencode": str(fake_oc),
                    "model": "shared-prov/missing",
                    "verify_launch_profile": {
                        "applied": "verify-prof",
                        "requested": "verify-prof",
                        "provenance": {"model": "profile"},
                    },
                    "verify_model": "shared-prov/missing",
                    "verify_variant": "high",
                    "verify_agent": "verify-agent",
                },
            )
            stderr_buf = io.StringIO()
            clean_env = {k: v for k, v in os.environ.items() if k != "NO_COLOR"}
            clean_env["FORCE_COLOR"] = "1"
            clean_env["TERM"] = "xterm-256color"
            with (
                mock.patch.dict(os.environ, clean_env, clear=True),
                mock.patch.object(
                    driver, "should_color", return_value=True
                ) as mock_color,
                contextlib.redirect_stderr(stderr_buf),
            ):
                rc, session_id, _log, argv = driver.run_opencode(
                    state,
                    run_dir,
                    item,
                    plan_path=plan_path,
                    prompt_path=prompt_path,
                    attempt_no=1,
                    fresh_session=True,
                    log_suffix="verify",
                    use_verifier_launch=True,
                )

            self.assertEqual(rc, 0)
            self.assertEqual(session_id, "ses_v_host_def")
            calls = json.loads(calls_file.read_text(encoding="utf-8"))
            self.assertEqual(len(calls), 2)
            self.assertNotIn("--model", argv)
            self.assertNotIn("--variant", argv)
            self.assertIn("--agent", argv)
            self.assertEqual(argv[argv.index("--agent") + 1], "verify-agent")
            self.assertTrue(
                any(call.args == (stderr_buf,) for call in mock_color.call_args_list)
            )
            self.assertIn("\x1b[", stderr_buf.getvalue())
            self.assertIn("host-default", stderr_buf.getvalue())


if __name__ == "__main__":
    unittest.main()

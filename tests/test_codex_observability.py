"""Behavioral tests for Codex HostLabels promotion, analytics, viewer, and dashboard.

Covers IPD `44zay-yeh26` (E-01..E-04, V-01..V-04):
1. `runner_shared.CODEX_HOST_LABELS` canonical identity, `host_labels_for_driver_id`,
   fresh-subprocess import independence from `agent_workflows.runners.codex`, and
   `initialize_run_core` single-action Codex state-profile resolution (`effort`,
   `launch_profile`, `no_verify`, and `cost_attribution_record(host="codex", ..., resolve_card=False)`).
2. `run_analytics_sources`: `DRIVER_GENERATIONS`, `_GENERATION_HOSTS`, `driver_generation`,
   `generation_host`, and `FIXTURE_ONLY_SOURCES["codex"]`.
3. `run_viewer`: `load_run_summary` driver attribution (via `driver.id` and `driver.path`,
   including `/tmp/other/codex.py` negative control) and `extract_log_metrics` Codex
   `turn.completed.usage` accounting without double-counting `cached_input_tokens`.
4. `run_dashboard`: `DASHBOARD_SCHEMA_VERSION == 9`, Codex `TOOL_CATEGORIES`, `_run_host`
   resolution across `driver.id`, `options`, `cost_attribution`, and session `formats`,
   and `session_stats` / `_codex_line` Codex JSONL parsing preserving `agy` and `oc` precedence.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    run_analytics_sources,
    run_dashboard,
    run_viewer,
    runner_profiles,
    runner_shared,
)
from agent_workflows.runners import codex as codex_runner
from tests.record_builder import RecordBuilder
from tests.repo_template import copy_template_repo


def _write_jsonl(path: Path, events: list[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(ev) for ev in events) + "\n",
        encoding="utf-8",
    )
    return path


def _make_approved_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    copy_template_repo(repo)
    RecordBuilder(repo).plan(
        id6="cdx001",
        title="Codex state profile test plan",
        slug="codex-profile",
        when="2026-12-08",
        plan_role="child",
        set="cdxset",
        order=1,
        status="approved",
        approval="2026-12-08, recorded via aw ipd set: status set to approved",
        readiness="go",
        scope_paths="src/demo.py",
        item_dependencies="none",
        priority="medium",
        work_kind="feature",
        author="test",
        highest_e_allocated="01",
        body=(
            "## Goal\nVerify Codex state-profile resolution.\n\n"
            "## Detailed Implementation Checklist (TODO)\n"
            "- [x] E-01 Create demo file.\n"
            "  - Depends on: none\n"
            "  - Expected outcome: demo file exists.\n"
            "  - Execution state: performed\n\n"
            "## Project conventions discovered (Step 0)\n- demo.\n\n"
            "## Findings\ndemo.\n\n"
            "## Proposed changes (ordered, validatable)\n1. src/demo.py: create.\n\n"
            "## Deferred / out of scope (with reason)\nnone.\n\n"
            "## Scope check\n- Over-scope: none.\n- Under-scope: none.\n\n"
            "## Required tests / validation\nManual check.\n\n"
            "## Spec / documentation sync\nN/A.\n\n"
            "## Open questions\nNone.\n\n"
            "## Validation and cross-check (verify before reporting done)\n"
            "- [x] V-01 validates E-01\n"
            "  - Required evidence: check.\n"
            "  - Observed evidence: verified.\n"
            "  - Result: pass\n\n"
            "## Approval and execution gate\n- Size assessment: standard\n"
        ),
    )
    subprocess.run(["git", "add", ".aw/records"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add cdx001"], cwd=repo, check=True)
    return repo


def _base_init_args(
    repo: Path,
    *,
    effort: str | None = None,
    validate: bool | None = None,
    no_verify: bool = False,
) -> argparse.Namespace:
    return argparse.Namespace(
        repo=str(repo),
        selectors=["cdx001"],
        action=None,
        yes=True,
        unattended=True,
        prepare_only=True,
        full_auto=False,
        allow_mixed=False,
        allow_drafts=False,
        with_dependencies=False,
        types=None,
        manifest=None,
        runbook=None,
        run_id=None,
        session=None,
        profile=None,
        model=None,
        effort=effort,
        agent=None,
        validate=validate,
        no_verify=no_verify,
        output_mode="clean",
        verbosity=0,
        self_finalize=True,
        isolate_worktree=True,
        max_items_per_session=4,
        label=None,
        review_variant=None,
        review_mode="single",
        add_dirs=None,
        allow_red_ci=None,
        allow_failed_checks=None,
        no_color=True,
        color=False,
    )


class TestCodexHostLabelsAndStateProfile:
    """V-01: Canonical CODEX_HOST_LABELS, driver import independence, and initialize_run_core."""

    def test_codex_host_labels_identity_and_resolver(self) -> None:
        assert runner_shared.CODEX_HOST_LABELS is codex_runner.CODEX_HOST_LABELS
        assert (
            runner_shared.host_labels_for_driver_id("codex_runipd")
            is runner_shared.CODEX_HOST_LABELS
        )
        assert (
            runner_shared.host_labels_for_driver_id("codex")
            is runner_shared.CODEX_HOST_LABELS
        )
        assert runner_shared.CODEX_HOST_LABELS.product == "Codex"
        assert runner_shared.CODEX_HOST_LABELS.shell_tool == "command_execution"

    def test_runner_shared_import_is_independent_of_codex_driver(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import sys; "
                    "from agent_workflows import runner_shared; "
                    "assert hasattr(runner_shared, 'CODEX_HOST_LABELS'); "
                    "assert runner_shared.host_labels_for_driver_id('codex_runipd') "
                    "is runner_shared.CODEX_HOST_LABELS; "
                    "assert 'agent_workflows.runners.codex' not in sys.modules, "
                    "sorted(m for m in sys.modules if 'runners' in m)"
                ),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"stderr={proc.stderr!r}\nstdout={proc.stdout!r}"

    def test_initialize_run_core_resolves_codex_state_profile_and_respects_no_verify(
        self, tmp_path: Path
    ) -> None:
        repo = _make_approved_repo(tmp_path)
        resolve_calls: list[dict[str, Any]] = []

        def fake_resolve(
            cfg: Any,
            *,
            runner: str,
            profile: str | None = None,
            variant: str | None = None,
            effort: str | None = None,
            agent: str | None = None,
            validate: bool | None = None,
        ) -> Any:
            resolve_calls.append(
                {
                    "runner": runner,
                    "profile": profile,
                    "variant": variant,
                    "effort": effort,
                    "agent": agent,
                    "validate": validate,
                }
            )
            eff = effort or "high"
            # Return validate=False on call 1 and validate=True on call 2 to prove both
            # directions: state profile sets no_verify when args.no_verify is False, and
            # args.no_verify=True is preserved even when the state profile sets validate=True.
            val = (len(resolve_calls) > 1) if validate is None else bool(validate)
            return SimpleNamespace(
                requested_profile=profile,
                applied_profile=profile,
                model="gpt-5.3-codex",
                variant=None,
                effort=eff,
                agent=None,
                validate=val,
                provenance={"model": "state-profile", "effort": "state-profile"},
            )

        with (
            mock.patch.object(runner_profiles, "load", return_value=SimpleNamespace()),
            mock.patch.object(
                runner_profiles, "state_profile_for_action", return_value="codex-exec"
            ),
            mock.patch.object(
                runner_profiles, "canonical_runner", return_value="codex"
            ),
            mock.patch.object(runner_profiles, "resolve", side_effect=fake_resolve),
        ):
            # Case 1: validate=None, no_verify=False -> state profile drives no_verify/validate
            args_default = _base_init_args(
                repo, effort="xhigh", validate=None, no_verify=False
            )
            run_dir_1 = runner_shared.initialize_run_core(
                args_default,
                host="codex",
                driver_path=Path(codex_runner.__file__),
                host_options={
                    "codex_executable": "codex",
                    "model": "gpt-5.1-codex",
                    "explicit_model": "gpt-5.1-codex",
                    "effort": "low",
                    "validate": True,
                    "no_verify": False,
                    "launch_profile": {
                        "requested": None,
                        "applied": "default",
                        "model": "gpt-5.1-codex",
                        "effort": "low",
                        "validate": True,
                        "provenance": {},
                    },
                },
                labels=runner_shared.CODEX_HOST_LABELS,
                expand_selectors_fn=codex_runner.expand_selectors,
                enforce_dependency_preflight_fn=codex_runner.enforce_dependency_preflight,
                announce_run_order_fn=lambda rdir, st: None,
                run_order_rationale_fn=lambda q, sel: "test",
                write_report_fn=lambda rdir, st: None,
            )

            # Case 2: explicit no_verify=True is respected even if profile would enable validate
            args_noverify = _base_init_args(
                repo, effort=None, validate=None, no_verify=True
            )
            run_dir_2 = runner_shared.initialize_run_core(
                args_noverify,
                host="codex",
                driver_path=Path(codex_runner.__file__),
                host_options={
                    "codex_executable": "codex",
                    "validate": False,
                    "no_verify": True,
                    "launch_profile": {},
                },
                labels=runner_shared.CODEX_HOST_LABELS,
                expand_selectors_fn=codex_runner.expand_selectors,
                enforce_dependency_preflight_fn=codex_runner.enforce_dependency_preflight,
                announce_run_order_fn=lambda rdir, st: None,
                run_order_rationale_fn=lambda q, sel: "test",
                write_report_fn=lambda rdir, st: None,
            )

        assert len(resolve_calls) == 2
        assert resolve_calls[0]["runner"] == "codex"
        assert resolve_calls[0]["profile"] == "codex-exec"
        assert resolve_calls[0]["effort"] == "xhigh"
        assert resolve_calls[0]["variant"] is None
        assert resolve_calls[0]["agent"] is None
        assert resolve_calls[0]["validate"] is None

        state_1 = runner_shared.load_state(run_dir_1)
        opts_1 = state_1["options"]
        assert opts_1["model"] == "gpt-5.3-codex"
        assert opts_1["explicit_model"] == "gpt-5.3-codex"
        assert opts_1["effort"] == "xhigh"
        assert opts_1["validate"] is False
        assert opts_1["no_verify"] is True
        lp_1 = opts_1["launch_profile"]
        assert lp_1["requested"] == "codex-exec"
        assert lp_1["applied"] == "codex-exec"
        assert lp_1["model"] == "gpt-5.3-codex"
        assert lp_1["effort"] == "xhigh"
        assert lp_1["validate"] is False
        assert lp_1["provenance"]["model"] == "state-profile"
        ca_1 = opts_1[runner_shared.COST_ATTRIBUTION_KEY]
        assert ca_1["host"] == "codex"
        assert ca_1["model"] == "gpt-5.3-codex"
        assert ca_1["model_source"] == "state-profile"
        assert ca_1["card_reason"] == runner_shared.CARD_HOST_NOT_READABLE

        state_2 = runner_shared.load_state(run_dir_2)
        opts_2 = state_2["options"]
        assert opts_2["effort"] == "high"
        assert opts_2["no_verify"] is True
        assert opts_2["validate"] is False


class TestCodexAnalyticsSources:
    """V-02: run_analytics_sources generation, host, and fixture-only honesty."""

    def test_codex_driver_generations_host_and_fixture_only_note(self) -> None:
        assert run_analytics_sources.DRIVER_GENERATIONS["codex.py"] == "codex_runipd"
        assert (
            run_analytics_sources.DRIVER_GENERATIONS["codex_runipd.py"]
            == "codex_runipd"
        )
        assert run_analytics_sources.generation_host("codex_runipd") == "codex"

        assert (
            run_analytics_sources.driver_generation(
                {"driver": {"path": "/repo/agent_workflows/runners/codex.py"}}
            )
            == "codex_runipd"
        )
        assert (
            run_analytics_sources.driver_generation(
                {"driver": {"path": "/repo/agent_workflows/codex_runipd.py"}}
            )
            == "codex_runipd"
        )
        assert (
            run_analytics_sources.driver_generation(
                {"driver": {"id": "codex_runipd", "path": None}}
            )
            == "codex_runipd"
        )

        assert "codex" in run_analytics_sources.FIXTURE_ONLY_SOURCES
        note = run_analytics_sources.FIXTURE_ONLY_SOURCES["codex"]
        assert "agent_workflows/runners/codex.py" in note
        assert "fake-CLI" in note


class TestCodexRunViewer:
    """V-03 (run_viewer): Driver path fallback and cached_input_tokens accounting."""

    @pytest.mark.parametrize(
        "driver_obj,expected_label",
        [
            ({"id": "codex_runipd", "path": None}, "Codex"),
            ({"id": "codex", "path": None}, "Codex"),
            ({"path": "/repo/agent_workflows/runners/codex.py"}, "Codex"),
            ({"path": "runners/codex.py"}, "Codex"),
            ({"path": r"C:\repo\agent_workflows\runners\codex.py"}, "Codex"),
            ({"path": "/repo/agent_workflows/codex_runipd.py"}, "Codex"),
            # Negative control: unrelated path stays stem "codex", not "Codex"
            ({"path": "/tmp/other/codex.py"}, "codex"),
        ],
    )
    def test_load_run_summary_codex_driver_attribution(
        self,
        tmp_path: Path,
        driver_obj: dict[str, Any],
        expected_label: str,
    ) -> None:
        run_dir = tmp_path / "run-codex-viewer"
        run_dir.mkdir(parents=True)
        (run_dir / "state.json").write_text(
            json.dumps(
                {
                    "run_id": "run-codex-viewer",
                    "driver": driver_obj,
                    "queue": [],
                    "selectors": [],
                }
            ),
            encoding="utf-8",
        )
        summary = run_viewer.load_run_summary(run_dir, repo_root=tmp_path)
        assert summary is not None
        assert summary.driver == expected_label

    def test_extract_log_metrics_codex_does_not_double_count_cached_input_tokens(
        self, tmp_path: Path
    ) -> None:
        log_path = _write_jsonl(
            tmp_path / "codex-session.jsonl",
            [
                {"type": "thread.started", "thread_id": "thr-001"},
                {"type": "turn.started"},
                {
                    "type": "turn.completed",
                    "usage": {
                        "input_tokens": 1200,
                        "cached_input_tokens": 300,
                        "output_tokens": 250,
                    },
                },
                {"type": "turn.started"},
                {
                    "type": "turn.completed",
                    "usage": {
                        "input_tokens": 500,
                        "cached_input_tokens": 500,
                        "output_tokens": 100,
                    },
                },
            ],
        )
        cost, tokens = run_viewer.extract_log_metrics(log_path)
        assert cost is None
        # Turn 1: uncached=900, cache=300, out=250, total=1450
        # Turn 2: uncached=0, cache=500, out=100, total=600
        assert tokens["input"] == 900
        assert tokens["cache"] == 800
        assert tokens["output"] == 350
        assert tokens["total"] == 2050


class TestCodexRunDashboard:
    """V-03 (run_dashboard): Schema version, TOOL_CATEGORIES, _run_host, and session_stats."""

    def test_schema_version_and_codex_tool_categories(self) -> None:
        assert run_dashboard.DASHBOARD_SCHEMA_VERSION == 9
        expected = {
            "command_execution": "shell",
            "file_change": "edit",
            "collab_tool_call": "subagent",
            "web_search": "web",
            "todo_list": "todo",
            "mcp_tool_call": "other",
        }
        for tool_name, expected_cat in expected.items():
            assert run_dashboard.TOOL_CATEGORIES[tool_name] == expected_cat
            assert run_dashboard.tool_category(tool_name) == expected_cat

    def test_run_host_resolves_codex_across_all_signals(self) -> None:
        assert (
            run_dashboard._run_host({"driver": {"id": "codex_runipd"}}, []) == "codex"
        )
        assert run_dashboard._run_host({"driver": {"id": "codex"}}, []) == "codex"
        assert run_dashboard._run_host({"driver": {"id": "codexx"}}, []) == "unknown"
        assert (
            run_dashboard._run_host({"options": {"codex": "/usr/bin/codex"}}, [])
            == "codex"
        )
        assert (
            run_dashboard._run_host(
                {"options": {"codex_executable": "/usr/local/bin/codex"}}, []
            )
            == "codex"
        )
        assert (
            run_dashboard._run_host(
                {"options": {"cost_attribution": {"host": "codex"}}}, []
            )
            == "codex"
        )
        assert run_dashboard._run_host({}, ["codex"]) == "codex"

    def test_session_stats_parses_codex_jsonl_and_preserves_host_precedence(
        self, tmp_path: Path
    ) -> None:
        codex_log = _write_jsonl(
            tmp_path / "codex-full.jsonl",
            [
                {
                    "type": "thread.started",
                    "thread_id": "019c0de0-0000-7000-8000-000000000042",
                },
                {"type": "turn.started"},
                {
                    "type": "item.started",
                    "item": {
                        "id": "cmd_1",
                        "type": "command_execution",
                        "command": "python3 -m pytest tests/test_demo.py",
                        "status": "in_progress",
                    },
                },
                {
                    "type": "item.completed",
                    "item": {
                        "id": "cmd_1",
                        "type": "command_execution",
                        "command": "python3 -m pytest tests/test_demo.py",
                        "aggregated_output": "1 passed in 0.12s",
                        "exit_code": 0,
                        "status": "completed",
                    },
                },
                {
                    "type": "item.completed",
                    "item": {
                        "id": "fc_1",
                        "type": "file_change",
                        "changes": [
                            {"path": "agent_workflows/a.py", "kind": "update"},
                            {"path": "agent_workflows/b.py", "kind": "update"},
                        ],
                        "status": "completed",
                    },
                },
                {
                    "type": "item.completed",
                    "item": {
                        "id": "sub_1",
                        "type": "collab_tool_call",
                        "result": "subagent done",
                        "status": "completed",
                    },
                },
                {
                    "type": "item.completed",
                    "item": {
                        "id": "web_1",
                        "type": "web_search",
                        "result": "search result payload",
                        "status": "completed",
                    },
                },
                {
                    "type": "item.completed",
                    "item": {
                        "id": "todo_1",
                        "type": "todo_list",
                        "items": [{"text": "step 1", "completed": True}],
                        "status": "completed",
                    },
                },
                {
                    "type": "item.completed",
                    "item": {
                        "id": "mcp_1",
                        "type": "mcp_tool_call",
                        "error": "mcp timeout",
                        "status": "failed",
                    },
                },
                {
                    "type": "turn.completed",
                    "usage": {
                        "input_tokens": 1200,
                        "cached_input_tokens": 300,
                        "output_tokens": 250,
                    },
                },
                {"type": "turn.failed", "error": {"message": "rate limit"}},
                {"type": "error", "message": "stream disconnected"},
            ],
        )

        stats = run_dashboard.session_stats(codex_log)
        assert stats["format"] == "codex"
        assert stats["host_session"] == "019c0de0-0000-7000-8000-000000000042"
        assert stats["steps"] == 1
        assert stats["has_tokens"] is True
        # Uncached input = 1200 - 300 = 900; cache_read = 300; context = 1200
        assert stats["input"] == 900.0
        assert stats["cache_read"] == 300.0
        assert stats["output"] == 250.0
        assert stats["context_first"] == 1200.0
        assert stats["context_max"] == 1200.0
        assert stats["tool_calls"] == 6
        assert stats["tool_errors"] == 1
        assert stats["tools"]["command_execution"] == 1
        assert stats["tools"]["file_change"] == 1
        assert stats["tools"]["collab_tool_call"] == 1
        assert stats["tools"]["web_search"] == 1
        assert stats["tools"]["todo_list"] == 1
        assert stats["tools"]["mcp_tool_call"] == 1
        assert stats["categories"] == {
            "shell": 1,
            "edit": 1,
            "subagent": 1,
            "web": 1,
            "todo": 1,
            "other": 1,
        }
        assert stats["commands"]["test"] == 1
        assert stats["files_edited"] == 2
        assert stats["tool_output_bytes"] == (
            len("1 passed in 0.12s".encode("utf-8"))
            + len("subagent done".encode("utf-8"))
            + len("search result payload".encode("utf-8"))
            + len("mcp timeout".encode("utf-8"))
        )
        assert stats["error_messages"] == 2

        # Precedence check: agy ("event" key) and oc ("type" + "part") still win over Codex types
        precedence_log = _write_jsonl(
            tmp_path / "precedence.jsonl",
            [
                {
                    "event": "step_update",
                    "type": "turn.completed",
                    "step_update": {
                        "state": "DONE",
                        "step_type": "agent_response",
                        "usage": {"input_tokens": 10, "output_tokens": 5},
                    },
                }
            ],
        )
        prec_stats = run_dashboard.session_stats(precedence_log)
        assert prec_stats["format"] == "agy"
        assert prec_stats["steps"] == 1
        assert prec_stats["input"] == 10.0

        oc_prec_log = _write_jsonl(
            tmp_path / "oc-precedence.jsonl",
            [
                {
                    "type": "turn.completed",
                    "part": {"tokens": {"input": 10, "output": 5}},
                }
            ],
        )
        oc_prec_stats = run_dashboard.session_stats(oc_prec_log)
        assert oc_prec_stats["format"] == "oc"

        # Standalone top-level Codex error without prior thread.started
        err_only_log = _write_jsonl(
            tmp_path / "codex-error-only.jsonl",
            [{"type": "error", "message": "authentication failed"}],
        )
        err_stats = run_dashboard.session_stats(err_only_log)
        assert err_stats["format"] == "codex"
        assert err_stats["error_messages"] == 1

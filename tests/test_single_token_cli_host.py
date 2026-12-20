"""Behavioral regression tests for single-token CLI host resolution (IPD 24pec-jum74)."""

from __future__ import annotations

import argparse
import functools
import json
import subprocess
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    host_sandbox_profile as hsp,
    render_stream,
    run_selection_policy as rsp,
    runner_profiles,
    runner_shared,
)
from tests.record_builder import RecordBuilder
from tests.repo_template import copy_template_repo
from tests.test_host_capability_extension import synthetic_gated_action
from tests.test_host_capability_wiring import bound_contract_action


def _custom_single_token_labels() -> runner_shared.HostLabels:
    return runner_shared.KIRO_HOST_LABELS._replace(
        id="custom_runipd",
        argv_tokens=("custom",),
    )


def _make_approved_repo(tmp_path: Path, *, id6: str = "hst001") -> Path:
    repo = tmp_path / "repo"
    copy_template_repo(repo)
    RecordBuilder(repo).plan(
        id6=id6,
        title="Single-token host test plan",
        slug="single-token-host",
        when="2026-12-09",
        plan_role="child",
        set="hstset",
        order=1,
        status="approved",
        approval="2026-12-09, recorded via aw ipd set: status set to approved",
        readiness="go",
        scope_paths="src/demo.py",
        item_dependencies="none",
        priority="medium",
        work_kind="feature",
        author="test",
        highest_e_allocated="01",
        body=(
            "## Goal\nVerify single-token CLI host resolution.\n\n"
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
    subprocess.run(["git", "commit", "-qm", f"add {id6}"], cwd=repo, check=True)
    return repo


def _base_init_args(repo: Path, *, selector: str = "hst001") -> argparse.Namespace:
    return argparse.Namespace(
        repo=str(repo),
        selectors=[selector],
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
        effort=None,
        agent=None,
        validate=None,
        no_verify=False,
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


def _run_preflight_refusal_check(
    tmp_path: Path,
    *,
    host_labels: runner_shared.HostLabels,
    expected_noun: str,
) -> None:
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    plan_dir = repo_dir / ".aw/records/plans/pending"
    plan_dir.mkdir(parents=True)
    plan_file = plan_dir / "20261209-test01-01-tst001-test-item.ipd.md"
    plan_file.write_text(
        RecordBuilder().plan(
            title="Test item",
            scope_paths="agent_workflows/runner_shared.py",
            text_only=True,
        ),
        encoding="utf-8",
    )

    run_dir = tmp_path / "run"
    run_dir.mkdir()

    item: dict[str, Any] = {
        "position": 1,
        "id6": "tst001",
        "setid": "test01",
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file),
        "path": str(plan_file),
    }
    state: dict[str, Any] = {
        "repo": str(repo_dir),
        "queue": [item],
        "run_id": f"run-test-{expected_noun}",
    }

    spawn_executor = mock.Mock(
        side_effect=AssertionError("spawn_executor must not be called")
    )
    spawn_verifier = mock.Mock(
        side_effect=AssertionError("spawn_verifier must not be called")
    )
    raw_launcher = mock.Mock(
        side_effect=AssertionError("raw_launcher must not be called")
    )

    captured_hosts: list[str] = []
    real_detect = hsp.detect_host_capabilities

    def spy_detect(host: str, *args: Any, **kwargs: Any) -> hsp.HostSandboxCapabilities:
        captured_hosts.append(host)
        return real_detect(host, *args, **kwargs)

    with (
        mock.patch.object(hsp, "detect_host_capabilities", side_effect=spy_detect),
        hsp.forced_runner_safety_verdicts(
            {hsp.CAP_COMMIT_GATEWAY: (False, "forced unavailable for test")}
        ),
        synthetic_gated_action(),
        bound_contract_action("execute", "_gated_for_test"),
    ):
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery=False,
            host_labels=host_labels,
            spawn_executor=spawn_executor,
            spawn_verifier=spawn_verifier,
            raw_launcher=raw_launcher,
            run_suite_check=lambda p, s: None,
            process_backlog_close=lambda *a, **k: None,
        )

    assert captured_hosts == [expected_noun]
    spawn_executor.assert_not_called()
    spawn_verifier.assert_not_called()
    raw_launcher.assert_not_called()

    assert item["status"] == "fail-gate"
    refusal = render_stream.refusal_of_item(item)
    assert refusal is not None
    assert refusal.code == rsp.SKIP_HOST_CAPABILITY_UNAVAILABLE
    assert (
        f"[RUN-HOST-CAPABILITY] Host {expected_noun} cannot enforce" in refusal.reason
    )
    assert f"then run: aw {expected_noun} run tst001" in refusal.reason
    assert host_labels.id not in refusal.reason

    events_file = run_dir / "events.jsonl"
    assert events_file.exists()
    events = [
        json.loads(line)
        for line in events_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    refusal_events = [
        ev for ev in events if ev.get("event") == "host-capability-unavailable"
    ]
    assert len(refusal_events) == 1
    assert refusal_events[0]["detail"] == refusal.reason


# Scenario 1: Direct resolve_cli_host matrix


@pytest.mark.core
@pytest.mark.parametrize(
    ("labels", "host", "expected"),
    [
        (runner_shared.OC_HOST_LABELS, None, "opencode"),
        (None, "oc_runipd", "opencode"),
        (None, "oc", "opencode"),
        (runner_shared.AGY_HOST_LABELS, None, "antigravity"),
        (None, "agy_runipd", "antigravity"),
        (None, "agy", "antigravity"),
        (runner_shared.KIRO_HOST_LABELS, None, "kiro"),
        (None, "kiro_runipd", "kiro"),
        (None, "kiro", "kiro"),
        (runner_shared.CODEX_HOST_LABELS, None, "codex"),
        (None, "codex_runipd", "codex"),
        (None, "codex", "codex"),
    ],
)
def test_resolve_cli_host_shipped_hosts(
    labels: runner_shared.HostLabels | None,
    host: str | None,
    expected: str,
) -> None:
    assert runner_shared.resolve_cli_host(labels=labels, host=host) == expected


@pytest.mark.core
def test_resolve_cli_host_custom_single_token_and_fallbacks() -> None:
    custom = _custom_single_token_labels()
    assert runner_shared.resolve_cli_host(labels=custom) == "custom"

    empty_tokens = custom._replace(argv_tokens=())
    assert runner_shared.resolve_cli_host(labels=empty_tokens) == "custom_runipd"

    blank_tokens = custom._replace(argv_tokens=("   ",))
    assert runner_shared.resolve_cli_host(labels=blank_tokens) == "custom_runipd"

    assert (
        runner_shared.resolve_cli_host(labels=None, host="unregistered_host")
        == "unregistered_host"
    )
    assert runner_shared.resolve_cli_host(labels=None, host=None) == "opencode"


# Scenario 2: initialize_run_core capability-detection host argument


@pytest.mark.parametrize(
    ("labels", "host_arg", "expected_noun"),
    [
        (runner_shared.KIRO_HOST_LABELS, "kiro", "kiro"),
        (runner_shared.CODEX_HOST_LABELS, "codex", "codex"),
        (_custom_single_token_labels(), "custom_runipd", "custom"),
    ],
)
def test_initialize_run_core_passes_cli_host_noun_to_capability_detection(
    tmp_path: Path,
    labels: runner_shared.HostLabels,
    host_arg: str,
    expected_noun: str,
) -> None:
    repo = _make_approved_repo(tmp_path)
    captured_hosts: list[str] = []

    def fake_detect(
        host: str, *args: Any, **kwargs: Any
    ) -> hsp.HostSandboxCapabilities:
        captured_hosts.append(host)
        return hsp.HostSandboxCapabilities()

    with mock.patch.object(hsp, "detect_host_capabilities", side_effect=fake_detect):
        runner_shared.initialize_run_core(
            _base_init_args(repo),
            host=host_arg,
            driver_path=None,
            host_options={"model": "initial-model"},
            labels=labels,
            expand_selectors_fn=functools.partial(
                runner_shared.expand_selectors, labels=labels
            ),
            enforce_dependency_preflight_fn=runner_shared.enforce_dependency_preflight,
            announce_run_order_fn=lambda rdir, st: None,
            run_order_rationale_fn=lambda q, sel: "test",
            write_report_fn=lambda rdir, st: None,
        )

    assert captured_hosts == [expected_noun]
    assert all(not h.endswith("_runipd") for h in captured_hosts)


# Scenario 3: initialize_run_core unmocked per-state profile resolution for Kiro and Codex


@pytest.mark.parametrize(
    ("labels", "host_arg", "profile_name", "expected_model", "expected_effort"),
    [
        (
            runner_shared.KIRO_HOST_LABELS,
            "kiro",
            "kiro-exec",
            "kiro-state-model",
            "high",
        ),
        (
            runner_shared.CODEX_HOST_LABELS,
            "codex",
            "codex-exec",
            "codex-state-model",
            "high",
        ),
    ],
)
def test_initialize_run_core_resolves_unmocked_state_profile_for_single_token_hosts(
    tmp_path: Path,
    labels: runner_shared.HostLabels,
    host_arg: str,
    profile_name: str,
    expected_model: str,
    expected_effort: str,
) -> None:
    repo = _make_approved_repo(tmp_path)
    cfg = runner_profiles.ProfileConfig(
        profiles={
            profile_name: runner_profiles.LaunchProfile(
                runner=host_arg,
                model=expected_model,
                effort=expected_effort,
            )
        },
        states={"execute": profile_name},
        present=True,
    )

    with (
        mock.patch.object(runner_profiles, "load", return_value=cfg),
        mock.patch.object(
            hsp, "detect_host_capabilities", return_value=hsp.HostSandboxCapabilities()
        ),
    ):
        run_dir = runner_shared.initialize_run_core(
            _base_init_args(repo),
            host=host_arg,
            driver_path=None,
            host_options={
                "model": "initial-model",
                "effort": "low",
            },
            labels=labels,
            expand_selectors_fn=functools.partial(
                runner_shared.expand_selectors, labels=labels
            ),
            enforce_dependency_preflight_fn=runner_shared.enforce_dependency_preflight,
            announce_run_order_fn=lambda rdir, st: None,
            run_order_rationale_fn=lambda q, sel: "test",
            write_report_fn=lambda rdir, st: None,
        )

    state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    options = state["options"]
    assert options["model"] == expected_model
    assert options["effort"] == expected_effort


# Scenario 4: execute_item_core host-capability preflight refusal for single-token hosts


@pytest.mark.core
@pytest.mark.parametrize(
    ("labels", "expected_noun"),
    [
        (runner_shared.KIRO_HOST_LABELS, "kiro"),
        (runner_shared.CODEX_HOST_LABELS, "codex"),
        (_custom_single_token_labels(), "custom"),
    ],
)
def test_execute_item_core_preflight_refusal_uses_cli_noun_for_single_token_hosts(
    tmp_path: Path,
    labels: runner_shared.HostLabels,
    expected_noun: str,
) -> None:
    _run_preflight_refusal_check(
        tmp_path,
        host_labels=labels,
        expected_noun=expected_noun,
    )


# Scenario 5: execute_item_core host-capability preflight refusal for multi-token hosts


@pytest.mark.core
@pytest.mark.parametrize(
    ("labels", "expected_noun"),
    [
        (runner_shared.OC_HOST_LABELS, "opencode"),
        (runner_shared.AGY_HOST_LABELS, "antigravity"),
    ],
)
def test_execute_item_core_preflight_refusal_uses_cli_noun_for_multi_token_hosts(
    tmp_path: Path,
    labels: runner_shared.HostLabels,
    expected_noun: str,
) -> None:
    _run_preflight_refusal_check(
        tmp_path,
        host_labels=labels,
        expected_noun=expected_noun,
    )

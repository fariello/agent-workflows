"""Offline behavioral cross-runner workflow parity tests for Codex (IPD `27viy-qeb81`).

Drives `tests/fake_codex_cli.py` with zero live API calls to verify:
1. `aw prompt run --host codex` / `--host openai-codex` and `aw prompt run --as <codex-profile>`
   routing through `prompt_run._prompt_adapter_for` and `prompt_run._build_host_prompt_argv`
   to `agent_workflows/runners/codex.py::main_prompt`.
2. `aw research run --with codex:gpt-6.1-sol@high --synthesizer codex:gpt-6.1-sol --commit`
   end-to-end through `_default_host_turn_runner` -> `codex.main_prompt`, including >200 KiB
   candidates, `.aw-research-inputs/` materialization with 64 KiB prompt bounding,
   `--re-synthesize`, and `assess_web_access("codex")`.
3. `attended_session` interactive Codex argv construction (`-C`, `-m`, TOML-encoded
   `-c model_reasoning_effort=...` via `variant` and `effort`, and `"--"` guard before
   dash-prefixed prompts), `pick_host`, and `aw work begin --host codex`.
4. `partition.format_shard("codex", ...)` and `aw partition --run codex`,
   `review_basis.rereview_host`, `coverage_record.write`, and `status_set._build_event_actor`
   plus unreviewed-approval runner hints.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    attended_session,
    cli,
    coverage_record,
    partition,
    prompt_run,
    research_contract as _rc,
    research_run,
    review_basis,
    run_dispatch,
    runner_profiles,
    status_set,
    term,
)
from agent_workflows.runners import codex as codex_runner
from tests import support
from tests.fake_codex_cli import (
    FakeCodexInstall,
    codex_qualified_scenario,
    install_fake_codex_cli,
)
from tests.record_builder import RecordBuilder


def _init_meta_v2_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    default_runner: str = "codex",
) -> Path:
    cfg_dir = tmp_path / "aw-config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))

    profiles_payload = {
        "schema_version": 1,
        "default_runner": default_runner,
        "profiles": {
            "codex-high": {
                "runner": "codex",
                "model": "gpt-6.1-sol",
                "effort": "high",
            },
            "codex-med": {
                "runner": "codex",
                "model": "gpt-5.3-codex",
                "effort": "medium",
            },
        },
    }
    (cfg_dir / "runner-profiles.json").write_text(
        json.dumps(profiles_payload, indent=2) + "\n", encoding="utf-8"
    )

    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "tester@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
    )
    (repo / ".aw" / "records" / "research").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "prompts" / "pending").mkdir(
        parents=True, exist_ok=True
    )
    (repo / ".aw" / "records" / "prompts" / "executed").mkdir(
        parents=True, exist_ok=True
    )
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    (repo / "README.md").write_text("# Codex Workflow Parity Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)
    return repo


def _run_aw(repo: Path, argv: list[str]) -> tuple[int, str, str]:
    old_cwd = os.getcwd()
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    try:
        os.chdir(repo)
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 1
    finally:
        os.chdir(old_cwd)
    return rc, out_buf.getvalue(), err_buf.getvalue()


def _install_codex_on_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    scripted_turns: list[dict[str, Any]] | None = None,
    assistant_text: str = "Codex turn completed.",
) -> FakeCodexInstall:
    scenario = codex_qualified_scenario(
        assistant_text=assistant_text,
        scripted_turns=list(scripted_turns or []),
    )
    install = install_fake_codex_cli(tmp_path / "fake-codex", scenario=scenario)
    bin_dir = str(install.executable.parent)
    existing_path = os.environ.get("PATH", "")
    monkeypatch.setenv(
        "PATH", f"{bin_dir}{os.pathsep}{existing_path}" if existing_path else bin_dir
    )
    return install


# --------------------------------------------------------------------------------------
# 1. prompt_run.py + codex.main_prompt
# --------------------------------------------------------------------------------------


def test_prompt_adapter_resolves_codex_and_alias_and_error_lists_codex() -> None:
    assert prompt_run._prompt_adapter_for("codex") is codex_runner.main_prompt
    assert prompt_run._prompt_adapter_for("openai-codex") is codex_runner.main_prompt

    with pytest.raises(
        (run_dispatch.RunDispatchError, runner_profiles.RunnerProfileError)
    ):
        prompt_run._prompt_adapter_for("unknown-host")

    # Verify the RunDispatchError message directly when canonical_runner returns an unsupported host.
    with mock.patch.object(
        runner_profiles, "canonical_runner", return_value="future-host"
    ):
        with pytest.raises(run_dispatch.RunDispatchError) as exc_info:
            prompt_run._prompt_adapter_for("future-host")
    assert "codex" in str(exc_info.value)


def test_prompt_run_host_codex_and_profile_end_to_end_via_fake_codex(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_meta_v2_repo(tmp_path, monkeypatch)
    install = _install_codex_on_path(
        tmp_path,
        monkeypatch,
        scripted_turns=[
            {"assistant_text": "Direct codex host reply."},
            {"assistant_text": "Codex profile reply."},
            {"assistant_text": "Codex profile override reply."},
        ],
    )

    # (a) `aw prompt run --host codex` with explicit --model and --effort routes to codex.main_prompt.
    rc1, out1, err1 = _run_aw(
        repo,
        [
            "prompt",
            "run",
            "--text",
            "Summarize the repository layout.",
            "--host",
            "codex",
            "--model",
            "gpt-6.1-sol",
            "--effort",
            "high",
            "--quiet",
        ],
    )
    assert rc1 == 0, out1 + err1

    # (b) `aw prompt run --as codex-high` resolves saved Codex profile's model and effort.
    rc2, out2, err2 = _run_aw(
        repo,
        [
            "prompt",
            "run",
            "--text",
            "Check README headings.",
            "--as",
            "codex-high",
            "--quiet",
        ],
    )
    assert rc2 == 0, out2 + err2

    # (c) Explicit --model / --variant override profile defaults on Codex.
    rc3, out3, err3 = _run_aw(
        repo,
        [
            "prompt",
            "run",
            "--text",
            "Override model and reasoning effort.",
            "--as",
            "codex-med",
            "--model",
            "o3",
            "--variant",
            "xhigh",
            "--quiet",
        ],
    )
    assert rc3 == 0, out3 + err3

    exec_invocations = [
        rec for rec in install.read_invocations() if rec.get("subcommand") == "exec"
    ]
    assert len(exec_invocations) == 3

    assert exec_invocations[0]["model"] == "gpt-6.1-sol"
    assert 'model_reasoning_effort="high"' in exec_invocations[0]["config_overrides"]
    assert "Summarize the repository layout." in exec_invocations[0]["prompt"]

    assert exec_invocations[1]["model"] == "gpt-6.1-sol"
    assert 'model_reasoning_effort="high"' in exec_invocations[1]["config_overrides"]
    assert "Check README headings." in exec_invocations[1]["prompt"]

    assert exec_invocations[2]["model"] == "o3"
    assert 'model_reasoning_effort="xhigh"' in exec_invocations[2]["config_overrides"]
    assert "Override model and reasoning effort." in exec_invocations[2]["prompt"]


# --------------------------------------------------------------------------------------
# 2. research_run.py + _default_host_turn_runner -> codex.main_prompt
# --------------------------------------------------------------------------------------


def test_research_known_hosts_and_assess_web_access_for_codex(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _init_meta_v2_repo(tmp_path, monkeypatch)
    cfg = runner_profiles.load()

    assert "codex" in research_run.KNOWN_HOST_TOKENS
    assert "openai-codex" in research_run.KNOWN_HOST_TOKENS

    sp1 = research_run.parse_participant_spec("codex:gpt-6.1-sol@high", cfg)
    assert (sp1.runner, sp1.model, sp1.effort, sp1.profile_name) == (
        "codex",
        "gpt-6.1-sol",
        "high",
        None,
    )

    sp2 = research_run.parse_participant_spec("openai-codex:gpt-5.3-codex@medium", cfg)
    assert (sp2.runner, sp2.model, sp2.effort, sp2.profile_name) == (
        "codex",
        "gpt-5.3-codex",
        "medium",
        None,
    )

    sp3 = research_run.parse_participant_spec("codex-high", cfg)
    assert (sp3.runner, sp3.model, sp3.effort, sp3.profile_name) == (
        "codex",
        "gpt-6.1-sol",
        "high",
        "codex-high",
    )

    sp4 = research_run.parse_participant_spec("codex", cfg)
    assert (sp4.runner, sp4.model, sp4.effort) == ("codex", None, None)

    posture = research_run.assess_web_access("codex")
    assert posture.status == "host-managed"
    assert "web_search" in posture.detail
    assert "sandbox" in posture.detail.lower()

    alias_posture = research_run.assess_web_access("openai-codex")
    assert alias_posture.status == "host-managed"
    assert "web_search" in alias_posture.detail

    disabled_posture = research_run.assess_web_access("codex", no_web=True)
    assert disabled_posture.status == "disabled"


def test_research_run_codex_end_to_end_large_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Runs `aw research run --with codex:gpt-6.1-sol@high --synthesizer codex:gpt-6.1-sol --commit` through `_default_host_turn_runner` -> `codex.main_prompt`."""
    repo = _init_meta_v2_repo(tmp_path, monkeypatch)

    # Build a >200 KiB candidate report to verify `.aw-research-inputs/` materialization
    # and 64 KiB argv prompt bounding on Codex.
    unique_marker = "CODEX-LARGE-CANDIDATE-SENTINEL-27VIY"
    large_candidate = (
        "## Executive Summary\nCodex offline candidate findings.\n\n"
        f"Marker: {unique_marker}\n\n"
        + (
            "Detailed benchmark evidence line for Codex research synthesis parity.\n"
            * 3300
        )
    )
    assert len(large_candidate.encode("utf-8")) > 210_000

    install = _install_codex_on_path(
        tmp_path,
        monkeypatch,
        scripted_turns=[
            # Turn 0: researcher (`codex:gpt-6.1-sol@high`, label `gpt-6-1-sol-high`)
            {
                "write_files": {
                    f"{research_run.OUTBOX_REL_DIR}/gpt-6-1-sol-high.md": large_candidate,
                },
                "assistant_text": "Wrote large Codex candidate report.",
            },
            # Turn 1: synthesizer (`codex:gpt-6.1-sol`, label `synthesizer`)
            {
                "write_files": {
                    f"{research_run.OUTBOX_REL_DIR}/synthesizer.md": (
                        "## Executive Summary\nInitial Codex synthesis over >200 KiB candidate.\n"
                    ),
                },
                "assistant_text": "Wrote initial Codex synthesis.",
            },
        ],
    )

    head_initial = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()

    rc1, out1, err1 = _run_aw(
        repo,
        [
            "research",
            "run",
            "--text",
            "# Codex Offline Research Parity\nCompare local execution invariants.",
            "--with",
            "codex:gpt-6.1-sol@high",
            "--synthesizer",
            "codex:gpt-6.1-sol",
            "--set",
            "codexres01",
            "--commit",
        ],
    )
    assert rc1 == 0, out1 + err1

    head_after_run1 = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    assert head_after_run1 != head_initial

    research_dir = repo / ".aw" / "records" / "research"
    published = sorted(research_dir.glob("*.md"))
    # Expect prompt (00) + candidate (01) + initial reconciliation synthesis (02).
    assert len(published) == 3, [p.name for p in published]
    assert any(p.name.endswith("reconciliation-report.md") for p in published)

    exec_invocations = [
        rec for rec in install.read_invocations() if rec.get("subcommand") == "exec"
    ]
    assert len(exec_invocations) == 2

    researcher_inv, synth_inv = exec_invocations[0], exec_invocations[1]
    assert researcher_inv["model"] == "gpt-6.1-sol"
    assert 'model_reasoning_effort="high"' in researcher_inv["config_overrides"]

    assert synth_inv["model"] == "gpt-6.1-sol"
    # Synthesizer prompt stays well below 64 KiB and points to `.aw-research-inputs/` instead of inlining >200 KiB.
    assert len(synth_inv["prompt"].encode("utf-8")) < 65_536
    assert research_run.INPUTS_REL_DIR in synth_inv["prompt"]
    assert unique_marker not in synth_inv["prompt"]

    # Ephemeral input/outbox dirs must not leak into the primary checkout.
    assert not (repo / research_run.INPUTS_REL_DIR).exists()
    assert not (repo / research_run.OUTBOX_REL_DIR).exists()


def test_research_run_codex_resynthesize_large_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Runs `aw research run --re-synthesize <set>` with Codex over a saved >200 KiB candidate."""
    repo = _init_meta_v2_repo(tmp_path, monkeypatch)

    unique_marker = "CODEX-RESYNTH-SENTINEL-27VIY"
    large_candidate = (
        "## Executive Summary\nSaved large candidate report for Codex re-synthesis.\n\n"
        f"Marker: {unique_marker}\n\n"
        + ("Saved candidate detail line for Codex re-synthesis verification.\n" * 3400)
    )
    assert len(large_candidate.encode("utf-8")) > 210_000

    install = _install_codex_on_path(
        tmp_path,
        monkeypatch,
        scripted_turns=[
            # Turn 0: researcher (`--no-synthesize`)
            {
                "write_files": {
                    f"{research_run.OUTBOX_REL_DIR}/gpt-6-1-sol-high.md": large_candidate,
                },
                "assistant_text": "Wrote saved candidate report.",
            },
            # Turn 1: `--re-synthesize` synthesizer
            {
                "write_files": {
                    f"{research_run.OUTBOX_REL_DIR}/synthesizer.md": (
                        "## Executive Summary\nRe-synthesized Codex reconciliation report.\n"
                    ),
                },
                "assistant_text": "Wrote re-synthesized Codex report.",
            },
        ],
    )

    rc1, out1, err1 = _run_aw(
        repo,
        [
            "research",
            "run",
            "--text",
            "# Codex Re-synthesis Parity\nVerify --re-synthesize with Codex.",
            "--with",
            "codex:gpt-6.1-sol@high",
            "--no-synthesize",
            "--set",
            "codexres02",
            "--commit",
        ],
    )
    assert rc1 == 0, out1 + err1
    head_before = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()

    rc2, out2, err2 = _run_aw(
        repo,
        [
            "research",
            "run",
            "--re-synthesize",
            "codexres02",
            "--synthesizer",
            "codex:gpt-6.1-sol",
            "--commit",
        ],
    )
    assert rc2 == 0, out2 + err2

    head_after = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    assert head_after != head_before

    exec_invocations = [
        rec for rec in install.read_invocations() if rec.get("subcommand") == "exec"
    ]
    assert len(exec_invocations) == 2
    resynth_inv = exec_invocations[1]
    assert resynth_inv["model"] == "gpt-6.1-sol"
    assert len(resynth_inv["prompt"].encode("utf-8")) < 65_536
    assert research_run.INPUTS_REL_DIR in resynth_inv["prompt"]
    assert unique_marker not in resynth_inv["prompt"]

    research_dir = repo / ".aw" / "records" / "research"
    recons = sorted(research_dir.glob("*reconciliation-report.md"))
    assert len(recons) == 1, [p.name for p in recons]
    parsed, err_name = _rc.parse_name(recons[0].name)
    assert err_name is None and parsed is not None


# --------------------------------------------------------------------------------------
# 3. attended_session.py + `aw work begin --host codex`
# --------------------------------------------------------------------------------------


def test_attended_session_codex_argv_pick_host_and_cli_parse(tmp_path: Path) -> None:
    assert "codex" in attended_session.HOSTS
    assert attended_session.HOST_BINARIES["codex"] == "codex"
    assert attended_session.RUNNER_TO_HOST["codex"] == "codex"
    assert attended_session.RUNNER_TO_HOST["openai-codex"] == "codex"

    wd = tmp_path / "wt"
    # Existing callers pass `variant`; Codex encodes TOML `-c model_reasoning_effort=...`.
    argv = attended_session.build_interactive_argv(
        "codex",
        workdir=wd,
        prompt="Execute plan abc123 now.",
        model="gpt-6.1-sol",
        variant="high",
    )
    assert argv == [
        "codex",
        "-C",
        str(wd),
        "-m",
        "gpt-6.1-sol",
        "-c",
        'model_reasoning_effort="high"',
        "Execute plan abc123 now.",
    ]

    # Alias `openai-codex`, optional `effort` overriding `variant`, and `--` guard before dash prompt.
    argv_dash = attended_session.build_interactive_argv(
        "openai-codex",
        workdir=wd,
        prompt="--check this dash-prefixed prompt",
        binary="/custom/codex",
        model="gpt-5.3-codex",
        variant="low",
        effort="xhigh",
    )
    assert argv_dash == [
        "/custom/codex",
        "-C",
        str(wd),
        "-m",
        "gpt-5.3-codex",
        "-c",
        'model_reasoning_effort="xhigh"',
        "--",
        "--check this dash-prefixed prompt",
    ]

    # Minimal argv without model/effort and without leading dash omits optional flags and `--`.
    assert attended_session.build_interactive_argv(
        "codex", workdir=wd, prompt="hello"
    ) == ["codex", "-C", str(wd), "hello"]

    # pick_host selects codex when preferred or when solely available on PATH.
    with mock.patch("shutil.which", side_effect=lambda b: f"/usr/bin/{b}"):
        assert attended_session.pick_host(["codex"]) == "codex"
        assert attended_session.pick_host(["openai-codex"]) == "codex"

    with mock.patch(
        "shutil.which",
        side_effect=lambda b: "/usr/bin/codex" if b == "codex" else None,
    ):
        assert attended_session.pick_host() == "codex"

    # CLI parser accepts `aw work begin <plan> --host codex`.
    parsed = cli._build_parser().parse_args(
        ["work", "begin", "att004", "--host", "codex"]
    )
    assert parsed.command == "work"
    assert parsed.work_command == "begin"
    assert parsed.host == "codex"


def test_work_begin_host_codex_launches_interactive_session(tmp_path: Path) -> None:
    from tests.test_freeze_time_refusal import _init_repo

    repo = _init_repo(tmp_path)
    RecordBuilder(repo).plan(
        id6="cdx004",
        title="Plan cdx004",
        when="2026-12-08",
        set="demo",
        order=1,
        slug="plan",
        status="approved",
        readiness="go-pending-approval",
        approval="2026-12-08, test",
        scope_paths="README.md",
        work_kind="feature",
        attended="required",
        history=[
            "- 2026-12-08 approved (tester): approved",
            "- 2026-12-08 /plan-review (tester): APPROVE",
        ],
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add attended plan"], cwd=repo, check=True)

    record = tmp_path / "codex-interactive-record.json"
    fake = support.make_fake_executable(
        tmp_path / "fake_interactive_codex",
        """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
Path(os.environ["FAKE_RECORD"]).write_text(
    json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd()}), encoding="utf-8"
)
sys.exit(0)
""",
    )
    buf = io.StringIO()
    with (
        mock.patch.object(term, "is_interactive", return_value=True),
        mock.patch.dict(os.environ, {"FAKE_RECORD": str(record)}),
        contextlib.redirect_stdout(buf),
    ):
        rc = cli.main(
            [
                "work",
                "begin",
                "cdx004",
                "--dir",
                str(repo),
                "--host",
                "codex",
                "--host-bin",
                str(fake),
            ]
        )
    assert rc == 0, buf.getvalue()
    rec = json.loads(record.read_text(encoding="utf-8"))
    worktree = (repo / ".aw" / "worktrees" / "cdx004").resolve()
    assert Path(rec["cwd"]).resolve() == worktree
    assert rec["argv"][:2] == ["-C", str(worktree)]
    assert "Execute plan cdx004" in rec["argv"][-1]


# --------------------------------------------------------------------------------------
# 4. partition.py, cli.py (`aw partition --run codex`), review_basis.py,
#    coverage_record.py, status_set.py
# --------------------------------------------------------------------------------------


def test_partition_format_shard_and_cli_parse_for_codex() -> None:
    assert (
        partition.format_shard("codex", ["pln001", "pln002"])
        == "aw codex run pln001 pln002"
    )
    assert (
        partition.format_shard(
            "codex",
            ["pln001"],
            action="review",
            model="gpt-6.1-sol",
            review_effort="high",
        )
        == "aw codex run --action review pln001 --model gpt-6.1-sol --review-effort high"
    )
    with pytest.raises(ValueError, match="--as cannot be combined with --run codex"):
        partition.format_shard("codex", ["pln001"], profile="codex-high")

    parsed = cli._build_parser().parse_args(["partition", "--run", "codex", "all"])
    assert parsed.command == "partition"
    assert parsed.run == "codex"


def test_review_basis_rereview_host_supports_codex(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _init_meta_v2_repo(tmp_path, monkeypatch, default_runner="codex")
    assert review_basis.rereview_host() == "codex"

    # Also verify stale_report_lines emits codex commands when host="codex".
    stale_small = [
        review_basis.StaleBasis(
            consumer="cns001",
            target="pre001",
            target_status="reviewed",
            reason="changed",
            run_id="run-1",
            consumer_status="reviewed",
        )
    ]
    lines_small = review_basis.stale_report_lines(stale_small, host="codex")
    assert any("aw codex run --action review cns001" in ln for ln in lines_small)

    stale_large = [
        review_basis.StaleBasis(
            consumer=f"cns{i:03d}",
            target="pre001",
            target_status="reviewed",
            reason="changed",
            run_id="run-1",
            consumer_status="reviewed",
        )
        for i in range(review_basis.PARTITION_SUGGEST_THRESHOLD + 1)
    ]
    lines_large = review_basis.stale_report_lines(stale_large, host="codex")
    assert any(
        "aw partition -t plans --action review --run codex --split-sets" in ln
        for ln in lines_large
    )


def test_coverage_record_write_attributes_codex_from_tool_string(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_meta_v2_repo(tmp_path, monkeypatch)
    plan_path = Path(
        RecordBuilder(repo).plan(
            id6="cov001",
            title="codex coverage target",
            when="2026-12-08",
            slug="codex-cov",
            set="covset",
            order=0,
            status="approved",
            readiness="go-pending-approval",
            approval="2026-12-08, human: approved",
            scope_paths="agent_workflows/demo.py",
            body="## Goal\n"
            + support.ready_plan_text(plan_id="cov001").split("\n## Goal\n", 1)[1],
        )
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add coverage plan"], cwd=repo, check=True)

    res = coverage_record.write(
        plan_path,
        "pass",
        model="gpt-6.1-sol",
        tool="aw codex run",
        commit=True,
        repo=repo,
    )
    assert res.written is True
    assert res.committed is True, res.detail

    commit_subject = subprocess.check_output(
        ["git", "log", "-1", "--pretty=%s"], cwd=repo, text=True
    ).strip()
    assert commit_subject == "coverage(codex): record the coverage answer for cov001"


def test_status_set_build_event_actor_and_remediation_hints_include_codex(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    actor_bare = status_set._build_event_actor("aw codex")
    assert actor_bare["tool"] == "aw codex"
    assert actor_bare["host"] == "codex"

    actor_run = status_set._build_event_actor(
        "aw codex run model=gpt-6.1-sol attempt=1", run_id="run-codex-1"
    )
    assert actor_run["tool"] == "aw codex run"
    assert actor_run["host"] == "codex"
    assert actor_run["model"] == "gpt-6.1-sol"
    assert actor_run["attempt"] == 1
    assert actor_run["run_id"] == "run-codex-1"

    # Unreviewed approval refusal hints include Codex in both human and JSON output.
    repo = _init_meta_v2_repo(tmp_path, monkeypatch)
    RecordBuilder(repo).plan(
        id6="unr001",
        title="unreviewed codex hint plan",
        when="2026-12-08",
        slug="unrev-codex",
        set="unrevset",
        order=1,
        status="to-review",
        scope_paths="README.md",
        body="## Goal\n"
        + support.ready_plan_text(plan_id="unr001").split("\n## Goal\n", 1)[1],
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "add unreviewed plan"], cwd=repo, check=True
    )

    rc_h, out_h, err_h = _run_aw(
        repo, ["ipd", "set", "approved", "unr001", "--by-human", "--yes", "--no-commit"]
    )
    assert rc_h == 2, out_h + err_h
    assert "aw codex review unr001" in (out_h + err_h)
    assert "aw codex run --full-auto unr001" in (out_h + err_h)

    rc_j, out_j, err_j = _run_aw(
        repo,
        [
            "ipd",
            "set",
            "approved",
            "unr001",
            "--by-human",
            "--yes",
            "--no-commit",
            "--json",
        ],
    )
    assert rc_j == 2, out_j + err_j
    payload = json.loads(out_j)
    next_cmds = [na["command"] for na in payload["next_actions"]]
    assert any(c == "aw codex review unr001" for c in next_cmds), next_cmds

    # Overriding with --allow-unreviewed mentions `aw agy|oc|codex run`.
    rc_ov, out_ov, err_ov = _run_aw(
        repo,
        [
            "ipd",
            "set",
            "approved",
            "unr001",
            "--by-human",
            "--allow-unreviewed",
            "--yes",
            "--no-commit",
        ],
    )
    assert rc_ov == 0, out_ov + err_ov
    assert "aw agy|oc|codex run" in (out_ov + err_ov)

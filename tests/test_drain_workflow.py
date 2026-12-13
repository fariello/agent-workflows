"""Behavioral tests for the `drain` workflow packaging and `aw drain` CLI runner."""

from __future__ import annotations

import io
import json
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    cli,
    engine,
    host_adapters,
    migration_compact,
    run_dispatch,
    runner_profiles,
)
from tests.support import REPO_ROOT, SOURCE_WORKFLOWS, init_repo

pytestmark = pytest.mark.core


def test_drain_manifest_skill_and_shim_conformance() -> None:
    workflows = engine.parse_manifest(SOURCE_WORKFLOWS)
    wf_map = {w.command: w for w in workflows}
    assert "drain" in wf_map
    wf = wf_map["drain"]
    assert wf.body == ".aw/system/workflows/drain/drain.md"
    assert (REPO_ROOT / wf.body).is_file()

    pkg = host_adapters.build_skill_package(wf)
    assert pkg.semantic_digest == host_adapters.compute_workflow_semantic_digest(wf)
    assert pkg.within_budget()

    shims = engine.generate_shim_members(workflows, SOURCE_WORKFLOWS)
    drain_shims = {p: c for p, c in shims.items() if p.endswith("/aw-drain.md")}
    assert len(drain_shims) == 2
    for path, content in drain_shims.items():
        tool = "opencode" if "opencode" in path else "claude"
        assert engine.validate_shim_grammar(content, tool)
        assert "drain/drain.md" in content
        assert not migration_compact.detect_shim_drift(content, content)


def test_drain_print_prompt_emits_session_directives_and_body(tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "repo")
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cli.main(
            [
                "drain",
                "codexrunner",
                "--dir",
                str(repo),
                "--agent-tag",
                "agy-9",
                "--research-roster",
                "default",
                "--no-include-prompts",
                "--allow-push",
                "--print-prompt",
            ]
        )
    assert rc == 0
    out = buf.getvalue()
    assert "## Session invocation parameters" in out
    assert "`agent_tag`: `agy-9`" in out
    assert "`slice_filter`: `codexrunner`" in out
    assert "`include_prompts`: `false`" in out
    assert "`include_research`: `true`" in out
    assert "`research_roster`: `default`" in out
    assert "`allow_approve`: `false`" in out
    assert "`allow_push`: `true`" in out
    assert "# Drain (autonomous repository queue drainer)" in out
    assert "aw research run" in out


def test_drain_dry_run_json_reports_runner_and_prompt_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = init_repo(tmp_path / "repo")
    # Seed one operational pending prompt and one research pending prompt via aw prompt new.
    for slug, kind in (("fix-queue", "run-once"), ("study-cache", "research")):
        with redirect_stdout(io.StringIO()):
            rc_new = cli.main(
                [
                    "prompt",
                    "new",
                    "--dir",
                    str(repo),
                    "--prompt-kind",
                    kind,
                    "--slug",
                    slug,
                    "--apply",
                ]
            )
            assert rc_new == 0

    monkeypatch.setattr(
        run_dispatch,
        "_load_config",
        lambda *_a, **_k: runner_profiles.ProfileConfig(),
    )
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cli.main(
            [
                "drain",
                "--dir",
                str(repo),
                "--host",
                "agy",
                "--agent-tag",
                "agy-dry",
                "--research-roster",
                "fast",
                "--dry-run",
                "--json",
            ]
        )
    assert rc == 0
    data = json.loads(buf.getvalue())
    assert data["cmd"] == "drain"
    assert data["dry_run"] is True
    assert data["runner"] == "agy"
    assert data["agent_tag"] == "agy-dry"
    assert data["include_prompts"] is True
    assert data["include_research"] is True
    assert data["research_roster"] == "fast"
    assert data["allow_approve"] is False
    assert data["allow_push"] is False
    assert data["queue"]["pending_operational_prompts"] == 1
    assert data["queue"]["pending_research_prompts"] == 1


def test_drain_dispatches_to_host_runner_and_cleans_temp_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = init_repo(tmp_path / "repo")
    monkeypatch.setattr(
        run_dispatch,
        "_load_config",
        lambda *_a, **_k: runner_profiles.ProfileConfig(),
    )

    captured: dict[str, Any] = {}

    def fake_adapter(argv: list[str]) -> int:
        captured["argv"] = list(argv)
        idx = argv.index("--file")
        pfile = Path(argv[idx + 1])
        captured["prompt_path"] = pfile
        captured["exists_during_run"] = pfile.is_file()
        captured["text"] = pfile.read_text(encoding="utf-8")
        return 0

    from agent_workflows import prompt_run

    monkeypatch.setattr(
        prompt_run,
        "_prompt_adapter_for",
        lambda runner: fake_adapter,
    )
    rc = cli.main(
        [
            "drain",
            "my-set",
            "--dir",
            str(repo),
            "--host",
            "oc",
            "--model",
            "openai/gpt-5",
            "--agent-tag",
            "oc-7",
            "--research-with",
            "agy:gemini-3-pro@high",
            "--timeout",
            "120m",
        ]
    )
    assert rc == 0
    assert captured["exists_during_run"] is True
    assert not captured["prompt_path"].exists()
    assert "--repo" in captured["argv"]
    assert "--model" in captured["argv"] and "openai/gpt-5" in captured["argv"]
    assert "--timeout" in captured["argv"] and "120m" in captured["argv"]
    assert "`agent_tag`: `oc-7`" in captured["text"]
    assert "`slice_filter`: `my-set`" in captured["text"]
    assert "`research_with`: `agy:gemini-3-pro@high`" in captured["text"]
    assert "# Drain (autonomous repository queue drainer)" in captured["text"]


@pytest.mark.slow
def test_installer_delivers_drain_to_consumer_repo() -> None:
    with tempfile.TemporaryDirectory() as td:
        repo = init_repo(Path(td) / "target")
        with redirect_stdout(io.StringIO()):
            engine.install_into_repo(repo, SOURCE_WORKFLOWS, yes=True, no_color=True)
        for rel in (
            ".aw/system/workflows/drain/drain.md",
            ".agents/skills/drain/SKILL.md",
            ".opencode/commands/aw-drain.md",
            ".claude/commands/aw-drain.md",
        ):
            assert (repo / rel).is_file(), rel

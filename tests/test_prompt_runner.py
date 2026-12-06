"""Behavioral tests for `aw prompt` / `aw prompts` parity, `aw prompt run`, and tracked prompt dispatch in `aw {oc,agy,kiro} run`."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import artifact_meta as _meta
from agent_workflows import cli
from agent_workflows import prompt_run
from agent_workflows import runner_shared


def _init_meta_v2_repo(tmp_path: Path) -> Path:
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
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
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


def _create_tracked_prompt(
    repo: Path,
    *,
    slug: str = "demo-task",
    prompt_kind: str = "run-once",
    body: str = "Inspect README.md and summarize its contents.\n",
) -> tuple[str, Path]:
    rc, out, err = _run_aw(
        repo,
        [
            "prompt",
            "new",
            "--prompt-kind",
            prompt_kind,
            "--slug",
            slug,
            "--apply",
        ],
    )
    assert rc == 0, out + err
    pending = sorted(
        (repo / ".aw" / "records" / "prompts" / "pending").glob("*.prompt.md")
    )
    matches = [p for p in pending if slug in p.name]
    assert len(matches) == 1, f"expected 1 prompt for {slug}, got {matches}"
    prompt_path = matches[0]
    existing = prompt_path.read_text(encoding="utf-8")
    prompt_path.write_text(existing.rstrip("\n") + "\n\n" + body, encoding="utf-8")
    id6 = _meta.file_id6(prompt_path)
    assert id6 is not None
    return id6, prompt_path


def test_strip_prompt_record_headers_removes_frontmatter_and_aw_comments() -> None:
    raw = (
        "\ufeff---\n"
        "id: 12abc-def34\n"
        "status: pending\n"
        "---\n"
        "<!-- aw-managed: metadata lives in .aw/records/meta/12abc-def34.jsonl -->\n"
        "<!-- aw-prompt: Kind: run-once | Set: demo | Order: 01 | Id: 12abc-def34 -->\n\n"
        "# Task\n\nDo the work cleanly.\n"
    )
    assert (
        prompt_run.strip_prompt_record_headers(raw)
        == "# Task\n\nDo the work cleanly.\n"
    )


def test_singular_and_plural_prompt_cli_parity(tmp_path: Path) -> None:
    repo = _init_meta_v2_repo(tmp_path)

    # `aw prompt new` (singular) mints a tracked prompt identically to `aw prompts new`.
    id6, prompt_path = _create_tracked_prompt(repo, slug="singular-parity")
    assert prompt_path.is_file()

    # `aw prompt run --dry-run` and `aw prompts run --dry-run` both work identically.
    rc1, out1, err1 = _run_aw(
        repo, ["prompt", "run", id6, "--host", "kiro", "--dry-run"]
    )
    assert rc1 == 0, out1 + err1
    assert "kiro" in (out1 + err1).lower()

    rc2, out2, err2 = _run_aw(
        repo, ["prompts", "run", id6, "--host", "kiro", "--dry-run"]
    )
    assert rc2 == 0, out2 + err2
    assert "kiro" in (out2 + err2).lower()

    # `aw prompt set` (singular) transitions status identically to `aw prompts set`.
    rc3, out3, err3 = _run_aw(
        repo, ["prompt", "set", "executed", id6, "--yes", "--no-commit"]
    )
    assert rc3 == 0, out3 + err3
    assert not prompt_path.exists()
    executed = list(
        (repo / ".aw" / "records" / "prompts" / "executed").glob(f"*{id6}*.prompt.md")
    )
    assert len(executed) == 1

    # Running a terminal prompt without --allow-terminal refuses with exit 2.
    rc4, out4, err4 = _run_aw(
        repo, ["prompt", "run", id6, "--host", "kiro", "--dry-run"]
    )
    assert rc4 == 2, out4 + err4
    assert "terminal status" in (out4 + err4).lower()

    # Passing --allow-terminal permits dry-run/re-run.
    rc5, out5, err5 = _run_aw(
        repo, ["prompt", "run", id6, "--host", "kiro", "--allow-terminal", "--dry-run"]
    )
    assert rc5 == 0, out5 + err5


def test_prompt_run_dispatches_clean_body_and_mark_executed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_meta_v2_repo(tmp_path)
    id6, prompt_path = _create_tracked_prompt(
        repo,
        slug="dispatch-body",
        body="Analyze module layout and report findings.\n",
    )

    captured: dict[str, Any] = {}

    def fake_adapter(argv: list[str]) -> int:
        captured["argv"] = list(argv)
        idx = argv.index("--file")
        captured["sent_text"] = Path(argv[idx + 1]).read_text(encoding="utf-8")
        return 0

    monkeypatch.setattr(prompt_run, "_prompt_adapter_for", lambda runner: fake_adapter)

    # Without --mark-executed: status stays pending.
    rc, out, err = _run_aw(
        repo,
        [
            "prompt",
            "run",
            id6,
            "--host",
            "oc",
            "--model",
            "openai/gpt-5",
            "--isolate-worktree",
            "--audit",
        ],
    )
    assert rc == 0, out + err
    assert "Analyze module layout and report findings." in captured["sent_text"]
    assert "aw-managed" not in captured["sent_text"]
    assert "---" not in captured["sent_text"]
    assert "--isolate-worktree" in captured["argv"]
    assert "--audit" in captured["argv"]
    assert "--model" in captured["argv"]
    assert prompt_path.exists(), "status should stay pending without --mark-executed"

    # With --mark-executed: clean exit 0 transitions pending -> executed.
    rc2, out2, err2 = _run_aw(
        repo,
        [
            "prompt",
            "run",
            id6,
            "--host",
            "kiro",
            "--mark-executed",
        ],
    )
    assert rc2 == 0, out2 + err2
    assert not prompt_path.exists()
    executed = list(
        (repo / ".aw" / "records" / "prompts" / "executed").glob(f"*{id6}*.prompt.md")
    )
    assert len(executed) == 1


def test_queue_runner_discovers_and_executes_tracked_prompt(tmp_path: Path) -> None:
    repo = _init_meta_v2_repo(tmp_path)
    id6, prompt_path = _create_tracked_prompt(
        repo,
        slug="queue-prompt",
        body="List all top-level files and exit cleanly.\n",
    )
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "add prompt"], cwd=repo, check=True)

    # 1. Selector expansion resolves prompt by id6, by file path, and by `all` with `--type prompt`.
    manifest: dict[str, Any] = {"plans": {}, "sets": {}}
    by_id = runner_shared.expand_selectors(
        manifest, [id6], repo=repo, labels=runner_shared.KIRO_HOST_LABELS
    )
    assert by_id == [id6]

    manifest2: dict[str, Any] = {"plans": {}, "sets": {}}
    by_path = runner_shared.expand_selectors(
        manifest2, [str(prompt_path)], repo=repo, labels=runner_shared.KIRO_HOST_LABELS
    )
    assert by_path == [id6]

    manifest3: dict[str, Any] = {"plans": {}, "sets": {}}
    by_type = runner_shared.expand_selectors(
        manifest3,
        ["all"],
        repo=repo,
        types=("prompt",),
        labels=runner_shared.KIRO_HOST_LABELS,
    )
    assert by_type == [id6]

    # 2. queue_artifact_path resolves the prompt cleanly.
    item_entry = {
        "artifact_type": "prompt",
        "id6": id6,
        "configured_file": str(prompt_path.relative_to(repo)),
    }
    assert (
        runner_shared.queue_artifact_path(repo, item_entry).resolve()
        == prompt_path.resolve()
    )

    # 3. `aw oc run` and `aw agy run` accept a tracked prompt id6 with --prepare-only.
    # (`aw kiro run` uses the exact same shared initialize_run_core/expand_selectors path once
    # a qualified Kiro V3 binary is present; its V3 qualification gate runs ahead of queue init.)
    for host in ("oc", "agy"):
        rc_p, out_p, err_p = _run_aw(
            repo,
            [host, "run", id6, "--repo", str(repo), "--prepare-only", "--yes"],
        )
        assert rc_p == 0, f"{host} run --prepare-only failed:\n{out_p}\n{err_p}"
        assert id6 in (out_p + err_p)

    # Verify frozen queue entry in the latest run state.
    runs_dir = repo / ".aw" / "records" / "runs"
    run_dirs = sorted(p for p in runs_dir.glob("run-*") if p.is_dir())
    assert run_dirs, "expected prepared run directory"
    latest_run = run_dirs[-1]
    state = json.loads((latest_run / "state.json").read_text(encoding="utf-8"))
    assert len(state["queue"]) == 1
    q_item = state["queue"][0]
    assert q_item["id6"] == id6
    assert q_item["artifact_type"] == "prompt"
    assert q_item["action"] == "execute"
    assert q_item["status"] == "queued"

    # 4. build_tracked_prompt_execution_prompt strips headers and preserves prompt prose.
    turn_prompt = runner_shared.build_tracked_prompt_execution_prompt(
        q_item, state, latest_run, prompt_path, repo
    )
    assert "List all top-level files and exit cleanly." in turn_prompt
    assert "aw-managed" not in turn_prompt

    # 5. execute_item_core executes the tracked prompt in an isolated lane, marks verification
    #    unavailable, tears down a clean lane, and sets disposition `executed` without mutating
    #    the prompt file on main.
    seen_prompt_text: list[str] = []

    def fake_spawn_executor(
        prompt_file: Path,
        *_args: Any,
        **_kwargs: Any,
    ) -> tuple[int, str | None, Path, list[str]]:
        seen_prompt_text.append(prompt_file.read_text(encoding="utf-8"))
        log_p = latest_run / "logs" / "prompt-turn.log"
        log_p.parent.mkdir(parents=True, exist_ok=True)
        log_p.write_text("ok\n", encoding="utf-8")
        return 0, "sess-prompt-1", log_p, ["fake-host"]

    runner_shared.execute_item_core(
        latest_run,
        state,
        q_item,
        False,
        host_labels=runner_shared.OC_HOST_LABELS,
        spawn_executor=fake_spawn_executor,
        spawn_verifier=fake_spawn_executor,
        raw_launcher=lambda *a, **k: (0, None, latest_run / "logs" / "noop.log", []),
        run_suite_check=lambda *a, **k: None,
        process_backlog_close=lambda *a, **k: None,
    )
    assert len(seen_prompt_text) == 1
    assert "List all top-level files and exit cleanly." in seen_prompt_text[0]
    assert q_item["status"] == "executed"
    assert q_item["verification_status"] == "unavailable"
    assert (
        prompt_path.exists()
    ), "queue execution must not auto-transition prompt on main"

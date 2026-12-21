"""Behavioral tests for `aw prompt` / `aw prompts` parity, `aw prompt run`, and tracked prompt dispatch in `aw {oc,agy,kiro} run`."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from agent_workflows import artifact_meta as _meta
from agent_workflows import cli
from agent_workflows import prompt_run
from agent_workflows import runner_shared
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests.record_builder import RecordBuilder

_RUN_HOSTS = (("oc", oc_runipd), ("agy", agy_runipd))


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


def _seed_approved_ipd(
    repo: Path,
    *,
    id6: str = "pln001",
    setid: str = "demo",
    order: int = 1,
    slug: str = "approved-plan",
) -> Path:
    return Path(
        RecordBuilder(repo).plan(
            id6=id6,
            set=setid,
            order=order,
            status="approved",
            plan_role="child",
            title=f"Plan {id6}",
            when="2026-12-07",
            slug=slug,
            disposition="pending",
            scope_paths="none",
            priority="medium",
            work_kind="feature",
            author="test",
            highest_e_allocated="01",
            approval="2026-12-07, test approved",
            readiness="go-pending-approval",
            item_dependencies="none",
            history=[
                "- 2026-12-07 approved (test): created.",
                "- 2026-12-07 /plan-review (test): APPROVE",
            ],
        )
    )


def _seed_to_review_spec(
    repo: Path,
    *,
    id6: str = "spc001",
    slug: str = "demo-spec",
) -> Path:
    return Path(
        RecordBuilder(repo).spec(
            id6=id6,
            status="to-review",
            title=f"Spec {id6}",
            when="2026-12-07",
            slug=slug,
        )
    )


def _init_prepared_run(
    mod: Any,
    repo: Path,
    *selectors: str,
    types: tuple[str, ...] = (),
    allow_mixed: bool = False,
) -> dict[str, Any]:
    cmd = [
        "start",
        *selectors,
        "--repo",
        str(repo),
        "--prepare-only",
        "--unattended",
    ]
    for t in types:
        cmd.extend(["--type", t])
    if allow_mixed:
        cmd.append("--allow-mixed")
    args = mod.build_parser().parse_args(cmd)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        run_dir = mod.initialize_run(args)
    state = json.loads((Path(run_dir) / "state.json").read_text(encoding="utf-8"))
    state["run_dir"] = str(run_dir)
    return state


def _run_dirs_in(repo: Path) -> list[Path]:
    runs_root = runner_shared.state_root(repo)
    return (
        sorted(p for p in runs_root.glob("run-*") if p.is_dir())
        if runs_root.exists()
        else []
    )


@pytest.mark.parametrize(("host_label", "mod"), _RUN_HOSTS)
def test_type_prompt_all_and_named_selectors_and_mismatch_refusal(
    tmp_path: Path, host_label: str, mod: Any
) -> None:
    repo = _init_meta_v2_repo(tmp_path)
    prompt_id, prompt_path = _create_tracked_prompt(
        repo,
        slug="typed-prompt",
        body="Inspect README.md and return a short summary.\n",
    )
    plan_id = "pln001"
    _seed_approved_ipd(repo, id6=plan_id)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", "seed artifacts"], cwd=repo, check=True
    )

    # 1. `all --type prompt` freezes the pending tracked prompt entry.
    state_all = _init_prepared_run(mod, repo, "all", types=("prompt",))
    assert state_all["options"]["types"] == ["prompt"]
    assert len(state_all["queue"]) == 1
    q_all = state_all["queue"][0]
    assert q_all["id6"] == prompt_id
    assert q_all["artifact_type"] == "prompt"
    assert q_all["action"] == "execute"

    # 2. `<prompt-file> --type prompt` and `<prompt-id6> --type prompt` freeze the prompt entry.
    rel_prompt = str(prompt_path.relative_to(repo))
    for selector in (rel_prompt, prompt_id):
        state_named = _init_prepared_run(mod, repo, selector, types=("prompt",))
        assert state_named["options"]["types"] == ["prompt"]
        assert len(state_named["queue"]) == 1
        q_named = state_named["queue"][0]
        assert q_named["id6"] == prompt_id
        assert q_named["artifact_type"] == "prompt"
        assert q_named["action"] == "execute"

    # 3. `<plan-id6> --type prompt` refuses with a mismatched-type error and creates no run dir.
    before_runs = _run_dirs_in(repo)
    with pytest.raises(runner_shared.DriverError) as exc_info:
        _init_prepared_run(mod, repo, plan_id, types=("prompt",))
    err_msg = str(exc_info.value)
    assert plan_id in err_msg, f"{host_label}: expected {plan_id} in {err_msg}"
    assert "prompt" in err_msg
    assert "ipd" in err_msg
    assert _run_dirs_in(repo) == before_runs


@pytest.mark.parametrize(("host_label", "mod"), _RUN_HOSTS)
def test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths(
    tmp_path: Path, host_label: str, mod: Any
) -> None:
    repo = _init_meta_v2_repo(tmp_path)
    prompt_id, prompt_path = _create_tracked_prompt(
        repo,
        slug="mixed-prompt",
        body="Summarize repository layout.\n",
    )
    plan_id = "pln001"
    plan_path = _seed_approved_ipd(repo, id6=plan_id)
    spec_id = "spc001"
    _seed_to_review_spec(repo, id6=spec_id)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", "seed artifacts"], cwd=repo, check=True
    )

    # 1. `all --type ipd --type spec --type prompt` without `--allow-mixed` refuses cleanly.
    with pytest.raises(runner_shared.DriverError) as exc_mixed:
        _init_prepared_run(mod, repo, "all", types=("ipd", "spec", "prompt"))
    assert "[RUN-MIXED-TYPES]" in str(exc_mixed.value)
    assert _run_dirs_in(repo) == []

    # 2. `<plan-id6> <prompt-id6>` without `--type` and without `--allow-mixed` triggers `[RUN-MIXED-TYPES]`.
    with pytest.raises(runner_shared.DriverError) as exc_named_mixed:
        _init_prepared_run(mod, repo, plan_id, prompt_id)
    assert "[RUN-MIXED-TYPES]" in str(exc_named_mixed.value)
    assert _run_dirs_in(repo) == []

    # 3. `resolve_selected_artifact_paths` puts prompt in `all_paths`, excludes it from `plan_paths`,
    #    and leaves `unresolved` empty.
    manifest = runner_shared.build_dynamic_manifest(
        repo, runner_shared.discover_plans(repo)
    )
    runner_shared.populate_manifest_prompts(manifest, repo)
    selection = runner_shared.resolve_selected_artifact_paths(
        repo, manifest, [plan_id, prompt_id]
    )
    assert selection.unresolved == ()
    assert [p.resolve() for p in selection.plan_paths] == [plan_path.resolve()]
    assert {p.resolve() for p in selection.all_paths} == {
        plan_path.resolve(),
        prompt_path.resolve(),
    }

    # 4. `all --type ipd --type spec --type prompt --allow-mixed` freezes all three types.
    state_mixed = _init_prepared_run(
        mod,
        repo,
        "all",
        types=("ipd", "spec", "prompt"),
        allow_mixed=True,
    )
    assert state_mixed["options"]["types"] == ["ipd", "spec", "prompt"]
    by_id = {entry["id6"]: entry for entry in state_mixed["queue"]}
    assert set(by_id) == {plan_id, spec_id, prompt_id}
    assert by_id[plan_id]["artifact_type"] == "ipd"
    assert by_id[spec_id]["artifact_type"] == "spec"
    assert by_id[prompt_id]["artifact_type"] == "prompt"
    assert by_id[prompt_id]["action"] == "execute"


def test_prompt_active_conflict_detection_and_fallback_row_rendering(
    tmp_path: Path,
) -> None:
    repo = _init_meta_v2_repo(tmp_path)
    prompt_id, prompt_path = _create_tracked_prompt(
        repo,
        slug="conflict-prompt",
        body="Check active runner conflict behavior.\n",
    )
    manifest = runner_shared.build_dynamic_manifest(
        repo, runner_shared.discover_plans(repo)
    )
    runner_shared.populate_manifest_prompts(manifest, repo)

    # 1. Active conflict detected when prompt path is passed in `selected_plan_paths`.
    with (
        patch(
            "agent_workflows.attention.get_active_runs_map",
            return_value={prompt_id: "running"},
        ),
        pytest.raises(runner_shared.DriverError) as exc_direct,
    ):
        runner_shared.enforce_no_active_runner_conflict(
            repo,
            [prompt_id],
            [prompt_path],
            manifest=None,
            on_conflict="refuse",
            stream=io.StringIO(),
        )
    assert prompt_id in str(exc_direct.value)

    # 2. Fallback row rendering when `attention.item_for_path` returns None builds a
    #    `tree == "prompts"` row from `manifest["prompts"]`.
    captured_items: list[Any] = []
    from agent_workflows import attention as _attention

    real_render_table = _attention.render_table

    def _spy_render_table(items: Any, *args: Any, **kwargs: Any) -> str:
        captured_items.extend(items)
        return real_render_table(items, *args, **kwargs)

    with (
        patch(
            "agent_workflows.attention.get_active_runs_map",
            return_value={prompt_id: "running"},
        ),
        patch("agent_workflows.attention.item_for_path", return_value=None),
        patch("agent_workflows.attention.render_table", side_effect=_spy_render_table),
        pytest.raises(runner_shared.DriverError) as exc_fallback,
    ):
        runner_shared.enforce_no_active_runner_conflict(
            repo,
            [prompt_id],
            [],
            manifest=manifest,
            on_conflict="refuse",
            stream=io.StringIO(),
        )
    assert prompt_id in str(exc_fallback.value)
    assert len(captured_items) == 1
    assert captured_items[0].id == prompt_id
    assert captured_items[0].tree == "prompts"
    assert captured_items[0].native_status == "pending"
    assert captured_items[0].path == prompt_path.relative_to(repo).as_posix()


def test_freeze_time_refusal_resolves_prompt_via_queue_artifact_path_fallback(
    tmp_path: Path,
) -> None:
    repo = _init_meta_v2_repo(tmp_path)
    prompt_id, prompt_path = _create_tracked_prompt(
        repo,
        slug="freeze-fallback-prompt",
        body="Perform a read-only check.\n",
    )

    # Non-empty prompt with empty `configured_file` resolves via `queue_artifact_path` and passes.
    valid_entry = {
        "id6": prompt_id,
        "artifact_type": "prompt",
        "initial_status": "pending",
        "status": "queued",
        "action": "execute",
        "configured_file": "",
    }
    runner_shared.enforce_freeze_time_refusal([valid_entry], repo=repo, color=False)

    # Stripping the prompt body proves the fallback actually read the prompt file on disk
    # (`PROMPT-EMPTY` rather than `RUN-NOT-FOUND`).
    header_only = "\n".join(
        line
        for line in prompt_path.read_text(encoding="utf-8").splitlines()
        if line.startswith("---")
        or line.startswith("id:")
        or line.startswith("status:")
        or line.startswith("<!--")
    )
    prompt_path.write_text(header_only + "\n", encoding="utf-8")
    with pytest.raises(runner_shared.DriverError) as exc_empty:
        runner_shared.enforce_freeze_time_refusal([valid_entry], repo=repo, color=False)
    msg = str(exc_empty.value)
    assert "PROMPT-EMPTY" in msg
    assert "RUN-NOT-FOUND" not in msg


@pytest.mark.parametrize(("host_label", "mod"), _RUN_HOSTS)
def test_empty_all_type_prompt_reports_prompt_not_ipds(
    tmp_path: Path, host_label: str, mod: Any
) -> None:
    repo = _init_meta_v2_repo(tmp_path)
    with pytest.raises(runner_shared.DriverError) as exc_info:
        _init_prepared_run(mod, repo, "all", types=("prompt",))
    msg = str(exc_info.value)
    assert "prompt" in msg, f"{host_label}: expected 'prompt' in {msg}"
    assert "IPDs" not in msg
    assert _run_dirs_in(repo) == []


def test_prompt_run_translates_exit_prompt_transport_ok_and_marks_executed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_meta_v2_repo(tmp_path)
    id6, prompt_path = _create_tracked_prompt(
        repo,
        slug="transport-ok-mark",
        body="Inspect repository layout and report findings.\n",
    )

    def fake_transport_ok_adapter(_argv: list[str]) -> int:
        return runner_shared.EXIT_PROMPT_TRANSPORT_OK

    monkeypatch.setattr(
        prompt_run, "_prompt_adapter_for", lambda _runner: fake_transport_ok_adapter
    )

    # Without --mark-executed: exit 10 translates to 0, hint is shown, status stays pending.
    rc1, out1, err1 = _run_aw(repo, ["prompt", "run", id6, "--host", "oc"])
    assert rc1 == 0, out1 + err1
    assert f"Next: aw prompt set executed {id6}" in (out1 + err1)
    assert prompt_path.exists()

    # With --mark-executed: exit 10 translates to 0 and transitions pending -> executed.
    rc2, out2, err2 = _run_aw(
        repo, ["prompt", "run", id6, "--host", "oc", "--mark-executed"]
    )
    assert rc2 == 0, out2 + err2
    assert not prompt_path.exists()
    executed = list(
        (repo / ".aw" / "records" / "prompts" / "executed").glob(f"*{id6}*.prompt.md")
    )
    assert len(executed) == 1

    # Non-success host exit code (e.g. 1) is preserved and does not mark executed.
    id6_fail, fail_path = _create_tracked_prompt(
        repo,
        slug="transport-fail-no-mark",
        body="Failing host turn.\n",
    )
    monkeypatch.setattr(
        prompt_run, "_prompt_adapter_for", lambda _runner: (lambda _argv: 1)
    )
    rc_fail, out_fail, err_fail = _run_aw(
        repo, ["prompt", "run", id6_fail, "--host", "oc", "--mark-executed"]
    )
    assert rc_fail == 1, out_fail + err_fail
    assert fail_path.exists()

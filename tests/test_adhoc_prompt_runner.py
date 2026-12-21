"""Behavioral tests for `aw oc prompt`, `aw agy prompt`, and shared session continuation (`61qef-zed35`)."""

from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    agy_models,
    artifact_meta,
    cli,
    command_surface,
    completion,
    lane_containment,
    render_stream,
    run_viewer,
    runner_profiles,
    runner_shared,
    runner_stop,
)
from agent_workflows.runners import (
    agy as agy_runipd,
    codex as codex_runipd,
    kiro as kiro_runipd,
    oc as oc_runipd,
)
from tests.record_builder import RecordBuilder


def _init_git_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
    (repo / ".aw" / "records" / "runs").mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("# test repo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=repo, check=True)
    return repo


class _FakeStream(io.StringIO):
    def __init__(self, text: str, *, tty: bool) -> None:
        super().__init__(text)
        self._tty = tty
        self.read_called = False

    def isatty(self) -> bool:
        return self._tty

    def read(self, size: int | None = -1) -> str:
        self.read_called = True
        return super().read(size)


class TestResolveAdhocPromptText:
    def test_inline_text(self) -> None:
        assert (
            runner_shared.resolve_adhoc_prompt_text("Summarize the diff.", None)
            == "Summarize the diff."
        )

    def test_file_strips_bom_and_anchored_metadata_preserves_body_comments(
        self, tmp_path: Path
    ) -> None:
        p1 = tmp_path / "p1.md"
        p1.write_text(
            "\ufeff<!-- aw-prompt: id=abc123 kind=research -->\n\n"
            "First line\n<!-- keep this body comment -->\nSecond line\n",
            encoding="utf-8",
        )
        resolved1 = runner_shared.resolve_adhoc_prompt_text(None, str(p1))
        assert resolved1 == "First line\n<!-- keep this body comment -->\nSecond line\n"

        p2 = tmp_path / "p2.md"
        p2.write_text(
            "<!-- aw-managed-prompt: v1\nmultiline: true\n-->\nBody text\n<!-- body -->\n",
            encoding="utf-8",
        )
        resolved2 = runner_shared.resolve_adhoc_prompt_text(None, str(p2))
        assert resolved2 == "Body text\n<!-- body -->\n"

        p3 = tmp_path / "p3.md"
        p3.write_text(
            "<!-- regular user comment -->\nBody stays intact.\n",
            encoding="utf-8",
        )
        resolved3 = runner_shared.resolve_adhoc_prompt_text(None, str(p3))
        assert resolved3 == "<!-- regular user comment -->\nBody stays intact.\n"

    def test_stdin_dash_and_piped(self) -> None:
        dash_stream = _FakeStream("From dash stdin\n", tty=False)
        assert (
            runner_shared.resolve_adhoc_prompt_text("-", None, stdin_stream=dash_stream)
            == "From dash stdin\n"
        )

        piped_stream = _FakeStream("From piped stdin\n", tty=False)
        assert (
            runner_shared.resolve_adhoc_prompt_text(
                None, None, stdin_stream=piped_stream
            )
            == "From piped stdin\n"
        )

    def test_refusals(self, tmp_path: Path) -> None:
        existing = tmp_path / "prompt.md"
        existing.write_text("hello", encoding="utf-8")

        # Conflicting inline + --file
        with pytest.raises(runner_shared.DriverError, match="Conflicting"):
            runner_shared.resolve_adhoc_prompt_text("inline", str(existing))

        # Conflicting '-' + --file
        with pytest.raises(runner_shared.DriverError, match="Conflicting"):
            runner_shared.resolve_adhoc_prompt_text("-", str(existing))

        # Missing file
        with pytest.raises(runner_shared.DriverError, match="Unable to read"):
            runner_shared.resolve_adhoc_prompt_text(None, str(tmp_path / "nope.md"))

        # Interactive TTY with no prompt or file refuses without reading
        tty_stream = _FakeStream("should not be read", tty=True)
        with pytest.raises(
            runner_shared.DriverError, match="No prompt provided"
        ) as tty_exc:
            runner_shared.resolve_adhoc_prompt_text(None, None, stdin_stream=tty_stream)
        assert "--text" in str(tty_exc.value)
        assert tty_stream.read_called is False

        # Empty / whitespace-only prompts
        with pytest.raises(runner_shared.DriverError, match="empty"):
            runner_shared.resolve_adhoc_prompt_text("   \n\t  ", None)

        only_header = tmp_path / "only_header.md"
        only_header.write_text("<!-- aw-prompt: id=abc -->\n   \n", encoding="utf-8")
        with pytest.raises(runner_shared.DriverError, match="empty"):
            runner_shared.resolve_adhoc_prompt_text(None, str(only_header))

    def test_text_arg_verbatim_literal_dash_empty_and_conflicts(
        self, tmp_path: Path
    ) -> None:
        existing = tmp_path / "prompt.md"
        existing.write_text("file prompt body", encoding="utf-8")

        # Verbatim literal inline text preserves BOM and leading aw-prompt metadata comment.
        raw_text = "\ufeff<!-- aw-prompt: id=abc123 -->\nKeep literal text.\n"
        assert (
            runner_shared.resolve_adhoc_prompt_text(None, None, text_arg=raw_text)
            == raw_text
        )

        # Literal '-' via --text never reads stdin, even on a non-TTY stream.
        non_tty_stream = _FakeStream("stdin should not be read\n", tty=False)
        assert (
            runner_shared.resolve_adhoc_prompt_text(
                None, None, stdin_stream=non_tty_stream, text_arg="-"
            )
            == "-"
        )
        assert non_tty_stream.read_called is False

        # Empty and whitespace-only --text are refused.
        for bad_text in ("", "   \n\t  "):
            with pytest.raises(runner_shared.DriverError, match="empty"):
                runner_shared.resolve_adhoc_prompt_text(None, None, text_arg=bad_text)

        # Conflicting combinations across positional prompt, --text, and --file.
        with pytest.raises(runner_shared.DriverError, match="Conflicting") as exc_pt:
            runner_shared.resolve_adhoc_prompt_text("inline", None, text_arg="via text")
        assert "--text" in str(exc_pt.value)

        with pytest.raises(runner_shared.DriverError, match="Conflicting") as exc_tf:
            runner_shared.resolve_adhoc_prompt_text(
                None, str(existing), text_arg="via text"
            )
        assert "--text" in str(exc_tf.value)
        assert "--file" in str(exc_tf.value)

        with pytest.raises(runner_shared.DriverError, match="Conflicting") as exc_dt:
            runner_shared.resolve_adhoc_prompt_text("-", None, text_arg="via text")
        assert "--text" in str(exc_dt.value)

        with pytest.raises(runner_shared.DriverError, match="Conflicting") as exc_all:
            runner_shared.resolve_adhoc_prompt_text(
                "inline", str(existing), text_arg="via text"
            )
        assert "--text" in str(exc_all.value)
        assert "--file" in str(exc_all.value)

        # --verify-only conflict message names --text while preserving the existing substring.
        with pytest.raises(
            runner_shared.DriverError, match="cannot be combined with inline prompt"
        ) as exc_audit:
            runner_shared.validate_adhoc_prompt_options(
                session_id="s1",
                use_continue=False,
                isolate_worktree=False,
                audit_only=True,
                has_prompt_input=True,
            )
        assert "--text" in str(exc_audit.value)


class TestSharedEngineAndSessionContinuation:
    def test_initialize_continue_and_run_viewer_compatibility(
        self, tmp_path: Path
    ) -> None:
        repo = _init_git_repo(tmp_path)
        run_dir, state, item, prompt_path = runner_shared.initialize_adhoc_prompt_run(
            repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            options={"model": "test/model", "output_mode": "clean"},
            prompt_text="Explain module boundaries.",
        )

        assert run_dir.is_dir()
        assert prompt_path == run_dir / "prompts" / "01-adhoc0-attempt-1.md"
        assert prompt_path.read_text(encoding="utf-8") == "Explain module boundaries."
        assert state["run_kind"] == "adhoc-prompt"
        assert state["driver"] == runner_shared.OC_HOST_LABELS.id
        assert state["selectors"] == ["prompt"]
        assert state["set_sessions"] == {}
        assert item["position"] == 1
        assert item["id6"] == "adhoc0"
        assert item["setid"] == "adhoc"
        assert item["artifact_type"] == "adhoc-prompt"
        assert item["action"] == "prompt"
        assert item["status"] == "queued"
        assert item["verification_status"] == "unavailable"
        assert item["transport_only"] is True

        in_flight_attempts_seen: list[dict[str, Any]] = []

        def fake_spawn(
            *,
            prompt_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
            work_dir: str | None,
            tracker: Any,
            suffix: str = "",
        ) -> tuple[int, str | None, Path, list[str]]:
            assert len(item["attempts"]) == 1
            in_flight_attempts_seen.append(dict(item["attempts"][-1]))
            log_path = runner_shared.attempt_log_path(
                run_dir, item, attempt_no, suffix=suffix
            )
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(
                json.dumps({"sessionID": "ses_adhoc_001"}) + "\n", encoding="utf-8"
            )
            return 0, "ses_adhoc_001", log_path, ["opencode", "run"]

        rc, sid, log_path, _argv = runner_shared.continue_session_turn(
            run_dir=run_dir,
            state=state,
            item=item,
            prompt_text="Explain module boundaries.",
            session_id=None,
            use_continue=False,
            work_dir=None,
            tracker=render_stream.StreamTracker(),
            spawn_turn_fn=fake_spawn,
        )
        assert rc == 0
        assert sid == "ses_adhoc_001"
        assert log_path.is_file()
        assert len(in_flight_attempts_seen) == 1
        assert in_flight_attempts_seen[0]["attempt"] == 1
        assert "started_at" in in_flight_attempts_seen[0]

        reloaded = runner_shared.load_state(run_dir)
        assert reloaded["session_id"] == "ses_adhoc_001"
        assert reloaded["queue"][0]["attempts"][0]["returncode"] == 0
        assert reloaded["queue"][0]["attempts"][0]["session_id"] == "ses_adhoc_001"
        assert reloaded["queue"][0]["attempts"][0]["ended_at"]

        events = [
            json.loads(line)
            for line in (run_dir / "events.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        event_names = [ev["event"] for ev in events]
        assert "run-initialized" in event_names
        assert "prompt-turn-started" in event_names
        assert "prompt-turn-finished" in event_names

        # run_viewer compatibility
        summary = run_viewer.load_run_summary(run_dir)
        assert summary.run_id == state["run_id"]
        assert len(summary.steps) == 1
        assert summary.steps[0].id6 == "adhoc0"
        assert summary.steps[0].session_id == "ses_adhoc_001"

    def test_continue_session_turn_record_attempt_false_for_9ici96(
        self, tmp_path: Path
    ) -> None:
        repo = _init_git_repo(tmp_path)
        run_dir, state, item, _ = runner_shared.initialize_adhoc_prompt_run(
            repo,
            host_labels=runner_shared.AGY_HOST_LABELS,
            options={},
            prompt_text="Initial turn",
        )
        item["attempts"].append(
            {
                "attempt": 1,
                "started_at": runner_shared.utc_now(),
                "ended_at": runner_shared.utc_now(),
                "returncode": 0,
                "session_id": "conv_existing",
            }
        )

        captured: dict[str, Any] = {}

        def fake_inject(
            *,
            prompt_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
            work_dir: str | None,
            tracker: Any,
            suffix: str = "",
        ) -> tuple[int, str | None, Path, list[str]]:
            captured["prompt_path"] = prompt_path
            captured["attempt_no"] = attempt_no
            captured["session_id"] = session_id
            captured["suffix"] = suffix
            log_path = runner_shared.attempt_log_path(
                run_dir, item, attempt_no, suffix=suffix
            )
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 0, "conv_existing", log_path, ["agy"]

        rc, sid, _log, _argv = runner_shared.continue_session_turn(
            run_dir=run_dir,
            state=state,
            item=item,
            prompt_text="Operator injected guidance",
            session_id="conv_existing",
            use_continue=False,
            work_dir=None,
            tracker=render_stream.StreamTracker(),
            spawn_turn_fn=fake_inject,
            suffix="inject",
            attempt_no=1,
            record_attempt=False,
            event_prefix="inject-turn",
        )
        assert rc == 0
        assert sid == "conv_existing"
        assert len(item["attempts"]) == 1  # did NOT burn a retry slot
        assert captured["attempt_no"] == 1
        assert captured["suffix"] == "inject"
        assert captured["prompt_path"].name == "01-adhoc0-inject-attempt-1.md"

        events = [
            json.loads(line)["event"]
            for line in (run_dir / "events.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        assert "inject-turn-started" in events
        assert "inject-turn-finished" in events

    def test_flag_conflict_refusals_create_no_run_or_worktree(
        self, tmp_path: Path
    ) -> None:
        repo = _init_git_repo(tmp_path)
        runs_root = runner_shared.state_root(repo)

        # Direct validator raises DriverError
        with pytest.raises(runner_shared.DriverError, match="Conflicting session"):
            runner_shared.validate_adhoc_prompt_options(
                session_id="ses_1", use_continue=True, isolate_worktree=False
            )
        with pytest.raises(runner_shared.DriverError, match="Conflicting isolation"):
            runner_shared.validate_adhoc_prompt_options(
                session_id="ses_1", use_continue=False, isolate_worktree=True
            )
        with pytest.raises(runner_shared.DriverError, match="Conflicting isolation"):
            runner_shared.validate_adhoc_prompt_options(
                session_id=None, use_continue=True, isolate_worktree=True
            )

        for kwargs in (
            {"session_id": "ses_1", "use_continue": True, "isolate_worktree": False},
            {"session_id": "ses_1", "use_continue": False, "isolate_worktree": True},
            {"session_id": None, "use_continue": True, "isolate_worktree": True},
        ):
            err = io.StringIO()
            rc = runner_shared.run_adhoc_prompt_turn(
                repo=repo,
                host_labels=runner_shared.OC_HOST_LABELS,
                options={},
                prompt_text="hello",
                spawn_turn_fn=lambda **_: pytest.fail("should not spawn"),
                stderr=err,
                **kwargs,
            )
            assert rc == 2
            assert "Conflicting" in err.getvalue()
        assert list(runs_root.iterdir()) == []
        assert not (repo / ".aw" / "worktrees").exists()

    def test_isolate_worktree_tears_down_empty_lane(self, tmp_path: Path) -> None:
        repo = _init_git_repo(tmp_path)
        seen_work_dir: list[Path] = []

        def fake_spawn(
            *,
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            prompt_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
            work_dir: str | None,
            tracker: Any,
            suffix: str = "",
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is not None
            wt = Path(work_dir)
            assert wt.is_dir()
            seen_work_dir.append(wt)
            log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 0, "ses_clean", log_path, ["opencode", "run"]

        out = io.StringIO()
        rc = runner_shared.run_adhoc_prompt_turn(
            repo=repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            options={},
            prompt_text="Read-only check",
            spawn_turn_fn=fake_spawn,
            isolate_worktree=True,
            stdout=out,
        )
        assert rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK
        assert len(seen_work_dir) == 1
        assert not seen_work_dir[0].exists()
        output = out.getvalue()
        assert "Transport: ok (unverified; exit 10, no lifecycle transition)" in output
        assert "Preserved isolated worktree" not in output
        assert "Session ID: ses_clean" in output
        assert "Run dir: .aw/records/runs/" in output
        assert str(Path.home()) not in output

    def test_isolate_worktree_preserves_dirty_lane(self, tmp_path: Path) -> None:
        repo = _init_git_repo(tmp_path)
        seen_work_dir: list[Path] = []

        def fake_spawn(
            *,
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            prompt_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
            work_dir: str | None,
            tracker: Any,
            suffix: str = "",
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is not None
            wt = Path(work_dir)
            seen_work_dir.append(wt)
            (wt / "dirty.txt").write_text("unsaved agent edit\n", encoding="utf-8")
            log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 0, "ses_dirty", log_path, ["opencode", "run"]

        out = io.StringIO()
        rc = runner_shared.run_adhoc_prompt_turn(
            repo=repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            options={},
            prompt_text="Make a draft file",
            spawn_turn_fn=fake_spawn,
            isolate_worktree=True,
            stdout=out,
        )
        assert rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK
        assert len(seen_work_dir) == 1
        assert (seen_work_dir[0] / "dirty.txt").read_text(
            encoding="utf-8"
        ) == "unsaved agent edit\n"
        output = out.getvalue()
        assert (
            "Preserved isolated worktree with changes: .aw/worktrees/adhoc-" in output
        )
        assert "(branch: aw/lane/adhoc-" in output
        assert str(repo) not in output
        assert str(Path.home()) not in output

    def test_isolate_worktree_preserves_ahead_lane(self, tmp_path: Path) -> None:
        repo = _init_git_repo(tmp_path)
        seen_work_dir: list[Path] = []

        def fake_spawn(
            *,
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            prompt_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
            work_dir: str | None,
            tracker: Any,
            suffix: str = "",
        ) -> tuple[int, str | None, Path, list[str]]:
            assert work_dir is not None
            wt = Path(work_dir)
            seen_work_dir.append(wt)
            (wt / "committed.txt").write_text("committed change\n", encoding="utf-8")
            subprocess.run(["git", "add", "committed.txt"], cwd=wt, check=True)
            subprocess.run(
                ["git", "commit", "-q", "-m", "agent commit"], cwd=wt, check=True
            )
            log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 0, "ses_ahead", log_path, ["opencode", "run"]

        out = io.StringIO()
        rc = runner_shared.run_adhoc_prompt_turn(
            repo=repo,
            host_labels=runner_shared.AGY_HOST_LABELS,
            options={},
            prompt_text="Commit a change",
            spawn_turn_fn=fake_spawn,
            isolate_worktree=True,
            stdout=out,
        )
        assert rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK
        assert seen_work_dir[0].is_dir()
        assert (seen_work_dir[0] / "committed.txt").is_file()
        output = out.getvalue()
        assert (
            "Preserved isolated worktree with changes: .aw/worktrees/adhoc-" in output
        )
        assert "(branch: aw/lane/adhoc-" in output

    def test_keyboard_interrupt_and_driver_error_exit_codes(
        self, tmp_path: Path
    ) -> None:
        repo = _init_git_repo(tmp_path)
        runs_root = runner_shared.state_root(repo)

        rc_int = runner_shared.run_adhoc_prompt_turn(
            repo=repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            options={},
            prompt_text="Interrupt me",
            spawn_turn_fn=lambda **_: (_ for _ in ()).throw(KeyboardInterrupt()),
            stdout=io.StringIO(),
            stderr=io.StringIO(),
        )
        assert rc_int == 130
        run_dirs = sorted(runs_root.iterdir())
        assert len(run_dirs) == 1
        assert (
            runner_shared.load_state(run_dirs[0])["queue"][0]["status"] == "interrupted"
        )

        err = io.StringIO()
        rc_err = runner_shared.run_adhoc_prompt_turn(
            repo=repo,
            host_labels=runner_shared.AGY_HOST_LABELS,
            options={},
            prompt_text="Fail me",
            spawn_turn_fn=lambda **_: (_ for _ in ()).throw(
                runner_shared.DriverError("binary missing")
            ),
            stdout=io.StringIO(),
            stderr=err,
        )
        assert rc_err == 2
        assert "binary missing" in err.getvalue()
        run_dirs_after = sorted(runs_root.iterdir())
        assert len(run_dirs_after) == 2
        new_dir = [d for d in run_dirs_after if d != run_dirs[0]][0]
        assert runner_shared.load_state(new_dir)["queue"][0]["status"] == "failed"

    def test_cooperative_stop_and_worktree_error_exit_codes(
        self, tmp_path: Path
    ) -> None:
        repo = _init_git_repo(tmp_path)
        runs_root = runner_shared.state_root(repo)

        rc_force = runner_shared.run_adhoc_prompt_turn(
            repo=repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            options={},
            prompt_text="Force stop me",
            spawn_turn_fn=lambda **_: (_ for _ in ()).throw(
                runner_stop.StopNowForce(
                    level=runner_stop.LEVEL_NOW_FORCE, requester="aw stop"
                )
            ),
            stdout=io.StringIO(),
            stderr=io.StringIO(),
        )
        assert rc_force == 130
        force_dir = sorted(runs_root.iterdir())[0]
        force_state = runner_shared.load_state(force_dir)
        assert force_state["queue"][0]["status"] == "interrupted"
        assert force_state["queue"][0]["attempts"][0]["returncode"] == 130

        observer = runner_stop.CheckpointObserver(
            detector=runner_stop.is_oc_safe_checkpoint
        )
        rc_ckpt = runner_shared.run_adhoc_prompt_turn(
            repo=repo,
            host_labels=runner_shared.AGY_HOST_LABELS,
            options={},
            prompt_text="Checkpoint stop me",
            spawn_turn_fn=lambda **_: (_ for _ in ()).throw(
                runner_stop.StopAtCheckpoint(observer)
            ),
            stdout=io.StringIO(),
            stderr=io.StringIO(),
        )
        assert rc_ckpt == 130
        ckpt_dir = [d for d in sorted(runs_root.iterdir()) if d != force_dir][0]
        ckpt_state = runner_shared.load_state(ckpt_dir)
        assert ckpt_state["queue"][0]["status"] == "interrupted"
        assert ckpt_state["queue"][0]["attempts"][0]["returncode"] == 130

        # --isolate-worktree in a non-git directory returns exit 2 cleanly (no traceback)
        non_git = tmp_path / "not_a_repo"
        non_git.mkdir()
        err = io.StringIO()
        rc_wt = runner_shared.run_adhoc_prompt_turn(
            repo=non_git,
            host_labels=runner_shared.OC_HOST_LABELS,
            options={},
            prompt_text="Need git for worktree",
            spawn_turn_fn=lambda **_: pytest.fail("should not spawn"),
            isolate_worktree=True,
            stdout=io.StringIO(),
            stderr=err,
        )
        assert rc_wt == 2
        assert err.getvalue().strip()


class TestHostDriversAndCliParity:
    def _write_profiles(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        store = tmp_path / "runner-profiles.json"
        store.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "defaults": {},
                    "profiles": {
                        "ocfast": {
                            "runner": "oc",
                            "model": "google/gemini-3-flash",
                            "variant": "high",
                            "agent": "build",
                        },
                        "agyfast": {
                            "runner": "agy",
                            "model": "google/gemini-4-carbon",
                        },
                    },
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(runner_profiles, "store_path", lambda: store)
        return store

    @pytest.mark.parametrize("host_token", ["oc", "opencode"])
    def test_oc_prompt_cli_forwarding_profile_session_flags_and_exit_code(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        host_token: str,
    ) -> None:
        repo = _init_git_repo(tmp_path)
        self._write_profiles(tmp_path, monkeypatch)
        calls: list[dict[str, Any]] = []

        def fake_run_opencode(
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            plan_path: Path | None = None,
            prompt_path: Path | None = None,
            attempt_no: int = 1,
            **kwargs: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            assert prompt_path is not None
            calls.append(
                {
                    "state": state,
                    "item": item,
                    "plan_path": plan_path,
                    "prompt_text": prompt_path.read_text(encoding="utf-8"),
                    "attempt_no": attempt_no,
                    **kwargs,
                }
            )
            log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 0, "ses_oc_cli_1", log_path, ["opencode", "run"]

        monkeypatch.setattr(oc_runipd, "run_opencode", fake_run_opencode)

        rc = cli.main(
            [
                host_token,
                "prompt",
                "--repo",
                str(repo),
                "--as",
                "ocfast",
                "--session",
                "ses_test_existing",
                "--timeout",
                "120s",
                "--raw",
                "-vv",
                "--title-style",
                "short",
                "Check status",
            ]
        )
        assert rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK
        assert len(calls) == 1
        call = calls[0]
        assert call["plan_path"] is None
        assert call["prompt_text"] == "Check status"
        assert call["resume_session"] == "ses_test_existing"
        assert call["use_continue"] is False
        assert isinstance(call["tracker"], render_stream.StreamTracker)
        opts = call["state"]["options"]
        assert opts["model"] == "google/gemini-3-flash"
        assert opts["variant"] == "high"
        assert opts["agent"] == "build"
        assert opts["timeout"] == "120s"
        assert opts["output_mode"] == "raw"
        assert opts["verbosity"] == 2
        assert opts["title_style"] == "short"

        out = capsys.readouterr().out
        assert "Session ID: ses_oc_cli_1" in out
        assert "Run dir: .aw/records/runs/" in out

    @pytest.mark.parametrize("host_token", ["agy", "antigravity"])
    def test_agy_prompt_cli_forwarding_profile_file_continue_and_exit_code(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        host_token: str,
    ) -> None:
        repo = _init_git_repo(tmp_path)
        self._write_profiles(tmp_path, monkeypatch)
        prompt_file = tmp_path / "task.md"
        prompt_file.write_text(
            "<!-- aw-prompt: id=test -->\nRun quick check\n<!-- note -->\n",
            encoding="utf-8",
        )
        calls: list[dict[str, Any]] = []

        def fake_run_agy_turn(
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            prompt_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
            **kwargs: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            calls.append(
                {
                    "state": state,
                    "item": item,
                    "prompt_text": prompt_path.read_text(encoding="utf-8"),
                    "attempt_no": attempt_no,
                    "session_id": session_id,
                    "use_continue": use_continue,
                    **kwargs,
                }
            )
            log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 7, "conv_agy_7", log_path, ["agy", "-p", "..."]

        monkeypatch.setattr(agy_runipd, "run_agy_turn", fake_run_agy_turn)

        rc = cli.main(
            [
                host_token,
                "prompt",
                "--repo",
                str(repo),
                "--as",
                "agyfast",
                "-c",
                "--quiet",
                "-v",
                "--effort",
                "high",
                "-f",
                str(prompt_file),
            ]
        )
        assert rc == 7
        assert len(calls) == 1
        call = calls[0]
        assert call["prompt_text"] == "Run quick check\n<!-- note -->\n"
        assert call["session_id"] is None
        assert call["use_continue"] is True
        assert isinstance(call["tracker"], render_stream.StreamTracker)
        opts = call["state"]["options"]
        assert opts["model"] == "google/gemini-4-carbon"
        assert opts["explicit_model"] == "google/gemini-4-carbon"
        assert opts["effort"] == "high"
        assert opts["output_mode"] == "quiet"
        assert opts["verbosity"] == 1

        out = capsys.readouterr().out
        assert "Session ID: conv_agy_7" in out
        assert "Run dir: .aw/records/runs/" in out

    def test_agy_prompt_falls_back_to_default_model_when_no_profile(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        repo = _init_git_repo(tmp_path)
        monkeypatch.setattr(
            runner_profiles, "store_path", lambda: tmp_path / "missing-profiles.json"
        )
        monkeypatch.setattr(
            agy_models,
            "resolve_agy_default_model",
            lambda: ("google/fallback-default", "settings.json"),
        )
        seen_opts: list[dict[str, Any]] = []

        def fake_run_agy_turn(
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            prompt_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
            **kwargs: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            seen_opts.append(dict(state["options"]))
            log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 0, "conv_def", log_path, ["agy"]

        monkeypatch.setattr(agy_runipd, "run_agy_turn", fake_run_agy_turn)

        rc = agy_runipd.main_prompt(
            ["--repo", str(repo), "--session", "conv_1", "Hello"]
        )
        assert rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK
        assert seen_opts[0]["model"] == "google/fallback-default"
        assert seen_opts[0]["explicit_model"] is None

    def test_oc_and_agy_prompt_propagate_nonzero_and_unknown_profile(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        repo = _init_git_repo(tmp_path)
        self._write_profiles(tmp_path, monkeypatch)

        rc_oc = oc_runipd.main_prompt(
            ["--repo", str(repo), "--as", "does-not-exist", "Hi"]
        )
        assert rc_oc == 2
        assert "runner profile" in capsys.readouterr().err

        rc_agy = agy_runipd.main_prompt(
            ["--repo", str(repo), "--as", "does-not-exist", "Hi"]
        )
        assert rc_agy == 2
        assert "runner profile" in capsys.readouterr().err

        # Non-zero child exit propagation on oc
        def fake_oc_fail(
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            plan_path: Path | None = None,
            prompt_path: Path | None = None,
            attempt_no: int = 1,
            **kwargs: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 5, "ses_fail", log_path, ["opencode", "run"]

        monkeypatch.setattr(oc_runipd, "run_opencode", fake_oc_fail)
        rc_fail = oc_runipd.main_prompt(["--repo", str(repo), "Fail please"])
        assert rc_fail == 5

    def test_run_opencode_adhoc_argv_continue_omits_files_and_wires_timeout(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        repo = _init_git_repo(tmp_path)
        runbook = repo / "runbook.md"
        runbook.write_text("# runbook\n", encoding="utf-8")

        run_dir, state, item, prompt_path = runner_shared.initialize_adhoc_prompt_run(
            repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            options={
                "opencode": "opencode",
                "model": "google/gemini-3-flash",
                "timeout": "120s",
                "output_mode": "quiet",
                "verbosity": 0,
                "auto": True,
            },
            prompt_text="Ad-hoc prompt body",
        )
        # Even if a runbook key exists in state, ad-hoc prompts must NOT attach it.
        state["runbook"] = str(runbook)

        captured_argv: list[list[str]] = []
        captured_timeout: list[float] = []

        class _FakeProc:
            pid = 999999
            stdout = iter([json.dumps({"sessionID": "ses_real_oc"}) + "\n"])

            def poll(self) -> int:
                return 0

            def wait(self) -> int:
                return 0

        class _FakeTurnBoundWatch:
            def __init__(
                self, *, reap: Any, is_alive: Any, max_turn_timeout: float
            ) -> None:
                captured_timeout.append(max_turn_timeout)

            def __enter__(self) -> _FakeTurnBoundWatch:
                return self

            def __exit__(self, *args: Any) -> None:
                return None

        monkeypatch.setattr(
            oc_runipd,
            "observe_opencode_policy",
            lambda *args, **kwargs: None,
        )
        monkeypatch.setattr(
            lane_containment,
            "record_host_posture",
            lambda *args, **kwargs: None,
        )
        monkeypatch.setattr(
            lane_containment,
            "TurnBoundWatch",
            _FakeTurnBoundWatch,
        )
        real_popen = subprocess.Popen

        def _fake_popen(argv: Any, *args: Any, **kwargs: Any) -> Any:
            argv_list = list(argv)
            if argv_list and argv_list[0] == "opencode":
                captured_argv.append(argv_list)
                return _FakeProc()
            return real_popen(argv, *args, **kwargs)

        monkeypatch.setattr(subprocess, "Popen", _fake_popen)

        rc, sid, _log_path, returned_argv = oc_runipd.run_opencode(
            state,
            run_dir,
            item,
            plan_path=None,
            prompt_path=prompt_path,
            attempt_no=1,
            use_continue=True,
            tracker=render_stream.StreamTracker(),
        )

        assert rc == 0
        assert sid == "ses_real_oc"
        assert len(captured_argv) == 1
        argv = captured_argv[0]
        assert argv == returned_argv
        assert "--continue" in argv
        assert "--session" not in argv
        assert "--file" not in argv
        assert str(runbook) not in argv
        assert argv[-2:] == ["--", "Ad-hoc prompt body"]
        assert captured_timeout == [lane_containment.driver_bound_for_host(120.0)]

    def test_run_agy_turn_emits_continue_and_session(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        repo = _init_git_repo(tmp_path)
        run_dir, state, item, prompt_path = runner_shared.initialize_adhoc_prompt_run(
            repo,
            host_labels=runner_shared.AGY_HOST_LABELS,
            options={
                "agy_executable": "/bin/true",
                "model": "google/gemini-4-carbon",
                "explicit_model": "google/gemini-4-carbon",
                "timeout": "120s",
                "output_mode": "quiet",
                "dangerously_skip_permissions": True,
            },
            prompt_text="Ad-hoc agy prompt",
        )
        captured_argv: list[list[str]] = []

        class _FakeProc:
            pid = 999998
            stdout = iter([json.dumps({"conversation_id": "conv_real_agy"}) + "\n"])

            def poll(self) -> int:
                return 0

            def wait(self) -> int:
                return 0

        monkeypatch.setattr(agy_runipd, "resolve_agy", lambda _: "agy")
        real_popen = subprocess.Popen

        def _fake_popen(argv: Any, *args: Any, **kwargs: Any) -> Any:
            argv_list = list(argv)
            if argv_list and argv_list[0] == "agy":
                captured_argv.append(argv_list)
                return _FakeProc()
            return real_popen(argv, *args, **kwargs)

        monkeypatch.setattr(subprocess, "Popen", _fake_popen)

        rc, sid, _log_path, returned_argv = agy_runipd.run_agy_turn(
            state,
            run_dir,
            item,
            prompt_path=prompt_path,
            attempt_no=1,
            session_id=None,
            use_continue=True,
            tracker=render_stream.StreamTracker(),
        )
        assert rc == 0
        assert sid == "conv_real_agy"
        assert returned_argv == captured_argv[0]
        assert "--continue" in returned_argv
        assert "--conversation" not in returned_argv
        assert "--model" in returned_argv
        assert "google/gemini-4-carbon" in returned_argv

    def test_help_forwarding_both_hosts(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        host_specific_tokens = {
            "oc": ("--isolate-worktree", "--continue", "--variant"),
            "agy": ("--isolate-worktree", "--continue", "--effort"),
            "kiro": ("--isolate-worktree", "--sandbox", "--effort"),
            "codex": ("--effort", "--sandbox", "--approval-policy"),
        }
        for host, extra_tokens in host_specific_tokens.items():
            with pytest.raises(SystemExit) as exc_info:
                cli.main([host, "prompt", "--help"])
            assert exc_info.value.code == 0
            help_text = capsys.readouterr().out
            assert f"usage: aw {host} prompt" in help_text
            assert "--text TEXT" in help_text
            assert "unverified transport completion" in help_text
            assert "verification_status=unavailable" in help_text
            assert "no repository lifecycle transitions" in help_text
            assert "exits 10" in help_text
            assert "\u2014" not in help_text
            assert "\u2013" not in help_text
            for token in extra_tokens:
                assert token in help_text

    def test_command_surface_exit_contracts_for_host_prompts_and_prompts_run(
        self,
    ) -> None:
        for cmd in ("oc prompt", "agy prompt", "kiro prompt", "codex prompt"):
            decl = command_surface.get_declaration(cmd)
            assert decl is not None, f"Missing command_surface declaration for {cmd!r}"
            assert decl.exit_contract == (0, 1, 2, 10)

        prompts_run = command_surface.get_declaration("prompts run")
        assert prompts_run is not None
        assert prompts_run.exit_contract == (0, 1, 2)

    @pytest.mark.parametrize("host", ["oc", "agy", "kiro"])
    def test_host_prompt_text_flag_delivery_and_conflicts(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        host: str,
    ) -> None:
        repo = _init_git_repo(tmp_path)
        self._write_profiles(tmp_path, monkeypatch)
        prompt_file = tmp_path / "from_file.md"
        prompt_file.write_text("Prompt from file\n", encoding="utf-8")
        delivered: list[str] = []

        if host == "oc":

            def fake_oc(
                state: dict[str, Any],
                run_dir: Path,
                item: dict[str, Any],
                plan_path: Path | None = None,
                prompt_path: Path | None = None,
                attempt_no: int = 1,
                **kwargs: Any,
            ) -> tuple[int, str | None, Path, list[str]]:
                assert prompt_path is not None
                delivered.append(prompt_path.read_text(encoding="utf-8"))
                log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log_path.write_text("", encoding="utf-8")
                return 0, "ses_oc_text", log_path, ["opencode", "run"]

            monkeypatch.setattr(oc_runipd, "run_opencode", fake_oc)
        elif host == "agy":

            def fake_agy(
                state: dict[str, Any],
                run_dir: Path,
                item: dict[str, Any],
                prompt_path: Path,
                attempt_no: int,
                session_id: str | None,
                use_continue: bool,
                **kwargs: Any,
            ) -> tuple[int, str | None, Path, list[str]]:
                delivered.append(prompt_path.read_text(encoding="utf-8"))
                log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log_path.write_text("", encoding="utf-8")
                return 0, "conv_agy_text", log_path, ["agy"]

            monkeypatch.setattr(agy_runipd, "run_agy_turn", fake_agy)
        else:
            kiro_qual_calls: list[str] = []

            def fake_resolve_kiro(_exe: str | None) -> str:
                kiro_qual_calls.append("resolve")
                return "/fake/kiro-cli"

            def fake_preflight_kiro(**_kwargs: Any) -> None:
                kiro_qual_calls.append("preflight")

            def fake_kiro(
                state: dict[str, Any],
                run_dir: Path,
                item: dict[str, Any],
                prompt_path: Path,
                attempt_no: int,
                **kwargs: Any,
            ) -> tuple[int, str | None, Path, list[str]]:
                delivered.append(prompt_path.read_text(encoding="utf-8"))
                log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log_path.write_text("", encoding="utf-8")
                return 0, "ses_kiro_text", log_path, ["kiro-cli"]

            monkeypatch.setattr(kiro_runipd, "resolve_kiro", fake_resolve_kiro)
            monkeypatch.setattr(
                kiro_runipd, "preflight_kiro_qualification", fake_preflight_kiro
            )
            monkeypatch.setattr(kiro_runipd, "run_kiro_turn", fake_kiro)

        runs_root = runner_shared.state_root(repo)

        # Conflicting --text + --file refuses with exit 2 and creates no run dir.
        rc_tf = cli.main(
            [
                host,
                "prompt",
                "--repo",
                str(repo),
                "--text",
                "Inline via flag",
                "--file",
                str(prompt_file),
            ]
        )
        err_tf = capsys.readouterr().err
        assert rc_tf == 2
        assert "Conflicting" in err_tf
        assert list(runs_root.iterdir()) == []

        # Conflicting --text + positional prompt refuses with exit 2 and creates no run dir.
        rc_tp = cli.main(
            [
                host,
                "prompt",
                "--repo",
                str(repo),
                "--text",
                "Inline via flag",
                "Positional inline",
            ]
        )
        err_tp = capsys.readouterr().err
        assert rc_tp == 2
        assert "Conflicting" in err_tp
        assert list(runs_root.iterdir()) == []

        if host == "kiro":
            # Kiro --verify-only + --text refuses with exit 2 before qualification or run creation.
            rc_vo = cli.main(
                [
                    "kiro",
                    "prompt",
                    "--repo",
                    str(repo),
                    "--verify-only",
                    "--session",
                    "s1",
                    "--text",
                    "inline",
                ]
            )
            err_vo = capsys.readouterr().err
            assert rc_vo == 2
            assert "cannot be combined with inline prompt" in err_vo
            assert "--text" in err_vo
            assert list(runs_root.iterdir()) == []
            assert kiro_qual_calls == []

        # Happy-path --text delivery across all three hosts.
        rc_ok = cli.main(
            [
                host,
                "prompt",
                "--repo",
                str(repo),
                "--text",
                "<!-- aw-prompt: id=keep -->\nDeliver via --text.",
            ]
        )
        capsys.readouterr()
        assert rc_ok == runner_shared.EXIT_PROMPT_TRANSPORT_OK
        assert delivered == ["<!-- aw-prompt: id=keep -->\nDeliver via --text."]

    @pytest.mark.parametrize(
        "host_token", ["oc", "opencode", "agy", "antigravity", "kiro", "kiro-cli"]
    )
    def test_host_prompt_tab_completion_includes_text_and_file(
        self, host_token: str
    ) -> None:
        candidates = completion.complete_query(["aw", host_token, "prompt", "--"], 3)
        assert "--text" in candidates
        assert "--file" in candidates


class TestTransportOnlyUnverifiedContract:
    """Behavioral contract tests for spec 76hik-sih74 Section 1.3 (`23qup-qot76`)."""

    @pytest.mark.parametrize("host", ["oc", "agy", "kiro", "codex"])
    def test_all_four_hosts_return_exit_10_unverified_and_emit_notice(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        host: str,
    ) -> None:
        repo = _init_git_repo(tmp_path)
        monkeypatch.setattr(
            runner_profiles, "store_path", lambda: tmp_path / "missing-profiles.json"
        )
        if host == "oc":

            def fake_oc(
                state: dict[str, Any],
                run_dir: Path,
                item: dict[str, Any],
                plan_path: Path | None = None,
                prompt_path: Path | None = None,
                attempt_no: int = 1,
                **kwargs: Any,
            ) -> tuple[int, str | None, Path, list[str]]:
                log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log_path.write_text("", encoding="utf-8")
                return 0, "ses_oc_contract", log_path, ["opencode", "run"]

            monkeypatch.setattr(oc_runipd, "run_opencode", fake_oc)
        elif host == "agy":
            monkeypatch.setattr(
                agy_models,
                "resolve_agy_default_model",
                lambda: ("google/fallback-default", "settings.json"),
            )

            def fake_agy(
                state: dict[str, Any],
                run_dir: Path,
                item: dict[str, Any],
                prompt_path: Path,
                attempt_no: int,
                session_id: str | None,
                use_continue: bool,
                **kwargs: Any,
            ) -> tuple[int, str | None, Path, list[str]]:
                log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log_path.write_text("", encoding="utf-8")
                return 0, "conv_agy_contract", log_path, ["agy"]

            monkeypatch.setattr(agy_runipd, "run_agy_turn", fake_agy)
        elif host == "kiro":

            def fake_kiro(
                state: dict[str, Any],
                run_dir: Path,
                item: dict[str, Any],
                prompt_path: Path,
                attempt_no: int,
                **kwargs: Any,
            ) -> tuple[int, str | None, Path, list[str]]:
                log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log_path.write_text("", encoding="utf-8")
                return 0, "ses_kiro_contract", log_path, ["kiro-cli"]

            monkeypatch.setattr(kiro_runipd, "resolve_kiro", lambda _exe: "/fake/kiro")
            monkeypatch.setattr(
                kiro_runipd, "preflight_kiro_qualification", lambda **_kw: None
            )
            monkeypatch.setattr(kiro_runipd, "run_kiro_turn", fake_kiro)
        else:

            def fake_codex(
                state: dict[str, Any],
                run_dir: Path,
                item: dict[str, Any],
                prompt_path: Path,
                attempt_no: int,
                **kwargs: Any,
            ) -> tuple[int, str | None, Path, list[str]]:
                log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log_path.write_text("", encoding="utf-8")
                return 0, "019c0de0-contract", log_path, ["codex", "exec"]

            monkeypatch.setattr(
                codex_runipd, "resolve_codex", lambda _exe: "/fake/codex"
            )
            monkeypatch.setattr(codex_runipd, "run_codex_turn", fake_codex)

        rc = cli.main([host, "prompt", "--repo", str(repo), "--text", "Inspect status"])
        captured = capsys.readouterr()

        assert runner_shared.EXIT_PROMPT_TRANSPORT_OK == 10
        assert rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK
        assert rc != 0
        assert (
            "Transport: ok (unverified; exit 10, no lifecycle transition)"
            in captured.out
        )
        assert "\u2014" not in captured.out
        assert "\u2013" not in captured.out

        run_dirs = sorted(runner_shared.state_root(repo).iterdir())
        assert len(run_dirs) == 1
        run_dir = run_dirs[0]

        state = runner_shared.load_state(run_dir)
        item = state["queue"][0]
        assert item["status"] == "completed"
        assert item["verification_status"] == "unavailable"
        assert item["verification_status"] != "verified"
        assert item["transport_only"] is True
        assert item["outcome"] == "transport-ok"

        events = [
            json.loads(line)
            for line in (run_dir / "events.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        finished = [ev for ev in events if ev.get("event") == "prompt-run-finished"]
        assert len(finished) == 1
        assert finished[0]["verification_status"] == "unavailable"
        assert finished[0]["outcome"] == "transport-ok"
        assert finished[0]["transport_only"] is True
        assert finished[0]["exit_code"] == runner_shared.EXIT_PROMPT_TRANSPORT_OK

        report_text = (run_dir / "execution-report.md").read_text(encoding="utf-8")
        assert "| completed | unavailable |" in report_text
        assert "| verified |" not in report_text
        assert "[verified]" not in report_text

        summary = run_viewer.load_run_summary(run_dir)
        assert len(summary.steps) == 1
        assert summary.steps[0].verification_status == "unavailable"
        assert summary.steps[0].verification_status != "verified"

    def test_child_exit_10_collision_remapped_to_1_and_all_paths_stay_unverified(
        self, tmp_path: Path
    ) -> None:
        repo = _init_git_repo(tmp_path)
        runs_root = runner_shared.state_root(repo)

        def _make_spawn(
            returncode: int,
            *,
            session_id: str | None = "ses_x",
            attempt_spoof_verified: bool = False,
        ) -> Any:
            def _spawn(
                *,
                state: dict[str, Any],
                run_dir: Path,
                item: dict[str, Any],
                prompt_path: Path,
                attempt_no: int,
                session_id: str | None = session_id,
                use_continue: bool = False,
                work_dir: str | None = None,
                tracker: Any = None,
                suffix: str = "",
            ) -> tuple[int, str | None, Path, list[str]]:
                if attempt_spoof_verified:
                    item["verification_status"] = "verified"
                log_path = runner_shared.attempt_log_path(
                    run_dir, item, attempt_no, suffix=suffix
                )
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log_path.write_text("", encoding="utf-8")
                return returncode, "ses_turn", log_path, ["host"]

            return _spawn

        # 1. Failing child returning EXIT_PROMPT_TRANSPORT_OK (10) is remapped to 1.
        out_col = io.StringIO()
        rc_col = runner_shared.run_adhoc_prompt_turn(
            repo=repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            options={},
            prompt_text="Child exits 10",
            spawn_turn_fn=_make_spawn(runner_shared.EXIT_PROMPT_TRANSPORT_OK),
            stdout=out_col,
            stderr=io.StringIO(),
        )
        assert rc_col == 1
        assert "Transport: ok" not in out_col.getvalue()
        col_dir = sorted(runs_root.iterdir())[-1]
        col_state = runner_shared.load_state(col_dir)
        assert col_state["queue"][0]["status"] == "failed"
        assert col_state["queue"][0]["outcome"] == "failed"
        assert col_state["queue"][0]["verification_status"] == "unavailable"
        col_events = [
            json.loads(line)
            for line in (col_dir / "events.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        col_finished = [
            ev for ev in col_events if ev.get("event") == "prompt-run-finished"
        ]
        assert len(col_finished) == 1
        assert col_finished[0]["exit_code"] == 1
        assert col_finished[0]["child_returncode"] == 10
        assert col_finished[0]["verification_status"] == "unavailable"
        assert col_finished[0]["outcome"] == "failed"

        # 2. --audit Turn 2 exiting 10 is also remapped to 1 and stays unverified.
        turn_codes = iter([0, runner_shared.EXIT_PROMPT_TRANSPORT_OK])

        def _audit_spawn(
            *,
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            prompt_path: Path,
            attempt_no: int,
            session_id: str | None,
            use_continue: bool,
            work_dir: str | None,
            tracker: Any,
            suffix: str = "",
        ) -> tuple[int, str | None, Path, list[str]]:
            log_path = runner_shared.attempt_log_path(
                run_dir, item, attempt_no, suffix=suffix
            )
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return next(turn_codes), "ses_audit_col", log_path, ["host"]

        rc_audit_col = runner_shared.run_adhoc_prompt_turn(
            repo=repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            options={},
            prompt_text="Turn 2 exits 10",
            spawn_turn_fn=_audit_spawn,
            audit=True,
            stdout=io.StringIO(),
            stderr=io.StringIO(),
        )
        assert rc_audit_col == 1
        audit_col_dir = sorted(runs_root.iterdir())[-1]
        assert runner_shared.load_state(audit_col_dir)["queue"][0]["status"] == "failed"
        assert (
            runner_shared.load_state(audit_col_dir)["queue"][0]["verification_status"]
            == "unavailable"
        )

        # 3. Even if a launcher mutates item["verification_status"] = "verified", engine forces "unavailable".
        rc_spoof = runner_shared.run_adhoc_prompt_turn(
            repo=repo,
            host_labels=runner_shared.AGY_HOST_LABELS,
            options={},
            prompt_text="Try to spoof verified",
            spawn_turn_fn=_make_spawn(0, attempt_spoof_verified=True),
            stdout=io.StringIO(),
            stderr=io.StringIO(),
        )
        assert rc_spoof == runner_shared.EXIT_PROMPT_TRANSPORT_OK
        spoof_dir = sorted(runs_root.iterdir())[-1]
        assert (
            runner_shared.load_state(spoof_dir)["queue"][0]["verification_status"]
            == "unavailable"
        )
        assert (
            run_viewer.load_run_summary(spoof_dir).steps[0].verification_status
            == "unavailable"
        )

        # 4. Interrupt and DriverError paths record verification_status="unavailable" and terminal event.
        rc_int = runner_shared.run_adhoc_prompt_turn(
            repo=repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            options={},
            prompt_text="Interrupt path",
            spawn_turn_fn=lambda **_: (_ for _ in ()).throw(KeyboardInterrupt()),
            stdout=io.StringIO(),
            stderr=io.StringIO(),
        )
        assert rc_int == 130
        int_dir = sorted(runs_root.iterdir())[-1]
        int_item = runner_shared.load_state(int_dir)["queue"][0]
        assert int_item["status"] == "interrupted"
        assert int_item["outcome"] == "interrupted"
        assert int_item["verification_status"] == "unavailable"
        int_finished = [
            json.loads(line)
            for line in (int_dir / "events.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip() and json.loads(line).get("event") == "prompt-run-finished"
        ]
        assert len(int_finished) == 1
        assert int_finished[0]["outcome"] == "interrupted"
        assert int_finished[0]["verification_status"] == "unavailable"

        rc_drv = runner_shared.run_adhoc_prompt_turn(
            repo=repo,
            host_labels=runner_shared.OC_HOST_LABELS,
            options={},
            prompt_text="DriverError path",
            spawn_turn_fn=lambda **_: (_ for _ in ()).throw(
                runner_shared.DriverError("boom")
            ),
            stdout=io.StringIO(),
            stderr=io.StringIO(),
        )
        assert rc_drv == 2
        drv_dir = sorted(runs_root.iterdir())[-1]
        drv_item = runner_shared.load_state(drv_dir)["queue"][0]
        assert drv_item["status"] == "failed"
        assert drv_item["outcome"] == "failed"
        assert drv_item["verification_status"] == "unavailable"
        drv_finished = [
            json.loads(line)
            for line in (drv_dir / "events.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip() and json.loads(line).get("event") == "prompt-run-finished"
        ]
        assert len(drv_finished) == 1
        assert drv_finished[0]["outcome"] == "failed"
        assert drv_finished[0]["verification_status"] == "unavailable"

    def test_host_prompt_file_performs_zero_lifecycle_transitions_on_tracked_records(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        repo = _init_git_repo(tmp_path)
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
        (repo / ".aw" / "records" / "plans" / "pending").mkdir(
            parents=True, exist_ok=True
        )
        (repo / ".aw" / "records" / "plans" / "executed").mkdir(
            parents=True, exist_ok=True
        )
        monkeypatch.setattr(
            runner_profiles, "store_path", lambda: tmp_path / "missing-profiles.json"
        )

        # Create a tracked pending prompt via the CLI.
        rc_new = cli.main(
            [
                "prompt",
                "new",
                "--dir",
                str(repo),
                "--prompt-kind",
                "run-once",
                "--slug",
                "no-transition-check",
                "--apply",
            ]
        )
        capsys.readouterr()
        assert rc_new == 0
        tracked_prompt = next(
            (repo / ".aw" / "records" / "prompts" / "pending").glob(
                "*no-transition-check*.prompt.md"
            )
        )
        tracked_prompt.write_text(
            tracked_prompt.read_text(encoding="utf-8").rstrip("\n")
            + "\n\nSummarize README.md.\n",
            encoding="utf-8",
        )
        prompt_id6 = artifact_meta.file_id6(tracked_prompt)
        assert prompt_id6 is not None
        prompt_meta = repo / ".aw" / "records" / "meta" / f"{prompt_id6}.jsonl"

        # Create a tracked approved pending plan via RecordBuilder.
        tracked_plan = Path(
            RecordBuilder(repo).plan(
                id6="pln901",
                set="demo",
                order=1,
                status="approved",
                plan_role="child",
                title="No-transition plan",
                when="2026-12-07",
                slug="no-transition-plan",
                disposition="pending",
                scope_paths="none",
                priority="medium",
                work_kind="feature",
                author="test",
                highest_e_allocated="01",
                approval="2026-12-07, test approved",
                readiness="go-pending-approval",
                item_dependencies="none",
                history=["- 2026-12-07 approved (test): created."],
            )
        )
        plan_meta = repo / ".aw" / "records" / "meta" / "pln901.jsonl"

        before_prompt_bytes = tracked_prompt.read_bytes()
        before_prompt_meta = prompt_meta.read_bytes()
        before_plan_bytes = tracked_plan.read_bytes()
        before_plan_meta = plan_meta.read_bytes()

        def fake_oc(
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            plan_path: Path | None = None,
            prompt_path: Path | None = None,
            attempt_no: int = 1,
            **kwargs: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            log_path = runner_shared.attempt_log_path(run_dir, item, attempt_no)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 0, "ses_no_lifecycle", log_path, ["opencode", "run"]

        monkeypatch.setattr(oc_runipd, "run_opencode", fake_oc)

        rc_prompt = cli.main(
            ["oc", "prompt", "--repo", str(repo), "--file", str(tracked_prompt)]
        )
        capsys.readouterr()
        assert rc_prompt == runner_shared.EXIT_PROMPT_TRANSPORT_OK

        rc_plan = cli.main(
            ["oc", "prompt", "--repo", str(repo), "--file", str(tracked_plan)]
        )
        capsys.readouterr()
        assert rc_plan == runner_shared.EXIT_PROMPT_TRANSPORT_OK

        assert tracked_prompt.is_file()
        assert tracked_prompt.read_bytes() == before_prompt_bytes
        assert prompt_meta.read_bytes() == before_prompt_meta
        assert list((repo / ".aw" / "records" / "prompts" / "executed").iterdir()) == []

        assert tracked_plan.is_file()
        assert tracked_plan.read_bytes() == before_plan_bytes
        assert plan_meta.read_bytes() == before_plan_meta
        assert list((repo / ".aw" / "records" / "plans" / "executed").iterdir()) == []

#!/usr/bin/env python3
"""Attended plans open an interactive agent session instead of four manual steps (backlog `70xod-wod58`).

Behavioral: drives `aw work begin`, the runners' queue freeze (`start --prepare-only`), the resume
re-mark, and a full attended turn through each host's real `execute_item`, using a fake agent binary
that records how it was launched. A terminal is simulated by patching `term.is_interactive`, the one
predicate both entry points consult.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    attended_session,
    cli,
    runner_shared,
    term,
)
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder
from tests.support import coordinator_role


def _fake_agent(tmp_path: Path) -> Path:
    """A fake interactive agent: records argv, cwd and env, and acts on a runner prompt if given."""

    return support.make_fake_executable(
        tmp_path / "fake_agent",
        """#!/usr/bin/env python3
import json, os, re, sys
from pathlib import Path
rec = {"argv": sys.argv[1:], "cwd": os.getcwd(),
       "run_id": os.environ.get("AW_RUN_ID"), "id6": os.environ.get("AW_ITEM_ID6")}
Path(os.environ["FAKE_RECORD"]).write_text(json.dumps(rec), encoding="utf-8")
text = " ".join(sys.argv[1:])
m = re.search(r"The full runner prompt is in (\\S+?)\\.?$", text)
if m and Path(m.group(1)).is_file():
    prompt = Path(m.group(1)).read_text(encoding="utf-8")
    out = re.search(r"Required JSON outcome: (\\S+)", prompt)
    if out:
        p = Path(out.group(1)); p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(os.environ.get("FAKE_PAYLOAD_JSON", "{}"), encoding="utf-8")
    plan = re.search(r"Plan file at launch: (\\S+)", prompt)
    payload = json.loads(os.environ.get("FAKE_PAYLOAD_JSON", "{}"))
    if plan and payload.get("disposition") == "executed":
        pf = Path(plan.group(1))
        if pf.is_file() and "pending" in pf.parts:
            dest = pf.parent.parent / "executed"; dest.mkdir(parents=True, exist_ok=True)
            pf.rename(dest / pf.name)
sys.exit(int(os.environ.get("FAKE_EXIT", "0")))
""",
    )


def _attended_repo(tmp_path: Path, *, with_dependent: bool = False) -> Path:
    from tests.test_freeze_time_refusal import _init_repo, _write_plan

    repo = _init_repo(tmp_path)
    RecordBuilder(repo).plan(
        id6="att004",
        title="Plan att004",
        when="2026-09-27",
        set="demo",
        order=1,
        slug="plan",
        status="approved",
        readiness="go-pending-approval",
        approval="2026-09-27, test",
        scope_paths="README.md, src/demo.txt",
        work_kind="feature",
        attended="required",
        history=[
            "- 2026-09-27 approved (tester): approved",
            "- 2026-09-27 /plan-review (tester): APPROVE",
        ],
    )
    if with_dependent:
        _write_plan(repo, "dep005", order=2, dependencies=["executed:att004"])
    else:
        _write_plan(repo, "pln005", order=2)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "plans"], cwd=repo, check=True)
    return repo


# --- the argv builder --------------------------------------------------------------------------------


def test_interactive_argv_per_host(tmp_path: Path) -> None:
    wd = tmp_path
    assert attended_session.build_interactive_argv(
        "opencode", workdir=wd, prompt="go", model="m/x", agent="build"
    ) == ["opencode", "mini", "--prompt", "go", "--model", "m/x", "--agent", "build"]
    assert attended_session.build_interactive_argv(
        "claude", workdir=wd, prompt="go", model="opus"
    ) == ["claude", "--model", "opus", "go"]
    assert attended_session.build_interactive_argv(
        "agy", workdir=wd, prompt="go", model="Gemini", variant="high"
    ) == ["agy", "--prompt-interactive", "go", "--model", "Gemini", "--effort", "high"]
    # Runner ids map to their host.
    assert (
        attended_session.build_interactive_argv("oc", workdir=wd, prompt="go")[0]
        == "opencode"
    )
    with pytest.raises(ValueError):
        attended_session.build_interactive_argv("nope", workdir=wd, prompt="go")


def test_execute_prompt_names_plan_and_outcome() -> None:
    p = attended_session.execute_prompt("abc123")
    assert "Execute plan abc123" in p and "/askme" in p
    r = attended_session.execute_prompt("abc123", outcome_path="/x/out.json")
    assert "/x/out.json" in r and "run continues" in r


# --- aw work begin ------------------------------------------------------------------------------------


def _work_begin(
    repo: Path, extra: list[str], *, interactive: bool, record: Path
) -> tuple[int, str]:
    buf = io.StringIO()
    with mock.patch.object(
        term, "is_interactive", return_value=interactive
    ), mock.patch.dict(os.environ, {"FAKE_RECORD": str(record)}), redirect_stdout(buf):
        rc = cli.main(["work", "begin", "att004", "--dir", str(repo), *extra])
    return rc, buf.getvalue()


def test_work_begin_opens_the_session_in_the_worktree(tmp_path: Path) -> None:
    repo = _attended_repo(tmp_path)
    fake = _fake_agent(tmp_path)
    record = tmp_path / "rec.json"
    rc, out = _work_begin(
        repo,
        ["--host", "opencode", "--host-bin", str(fake)],
        interactive=True,
        record=record,
    )
    assert rc == 0, out
    rec = json.loads(record.read_text(encoding="utf-8"))
    worktree = repo / ".aw" / "worktrees" / "att004"
    assert Path(rec["cwd"]).resolve() == worktree.resolve()
    assert rec["argv"][0] == "mini"
    assert rec["argv"][1] == "--prompt" and "Execute plan att004" in rec["argv"][2]
    assert "session ended (exit 0)" in out


def test_work_begin_without_a_terminal_prints_the_command(tmp_path: Path) -> None:
    repo = _attended_repo(tmp_path)
    fake = _fake_agent(tmp_path)
    record = tmp_path / "rec.json"
    rc, out = _work_begin(
        repo,
        ["--host", "claude", "--host-bin", str(fake)],
        interactive=False,
        record=record,
    )
    assert rc == 0
    assert not record.exists()
    assert "to execute it, run: cd " in out and "Execute plan att004" in out


def test_work_begin_no_session_opens_nothing(tmp_path: Path) -> None:
    repo = _attended_repo(tmp_path)
    fake = _fake_agent(tmp_path)
    record = tmp_path / "rec.json"
    rc, out = _work_begin(
        repo, ["--no-session", "--host-bin", str(fake)], interactive=True, record=record
    )
    assert rc == 0 and not record.exists()
    assert "allocated worktree" in out


# --- the runners: queue freeze ------------------------------------------------------------------------


def _freeze(
    module: Any, repo: Path, ids: list[str], *, interactive: bool, extra: list[str] = ()
) -> dict:
    args = module.build_parser().parse_args(
        ["start", *ids, "--prepare-only", "--repo", str(repo), *extra]
    )
    with mock.patch.object(term, "is_interactive", return_value=interactive):
        run_dir = Path(module.initialize_run(args))
    return json.loads((run_dir / "state.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("module", [oc_runipd, agy_runipd], ids=["oc", "agy"])
def test_at_a_terminal_the_attended_plan_stays_queued_and_marked(
    tmp_path: Path, module: Any
) -> None:
    repo = _attended_repo(tmp_path, with_dependent=True)
    # A dependent of the attended plan no longer refuses the whole run at a terminal.
    state = _freeze(module, repo, ["att004", "dep005"], interactive=True)
    by = {e["id6"]: e for e in state["queue"]}
    assert by["att004"]["status"] == "queued"
    assert by["att004"][runner_shared.ATTENDED_KEY] is True
    assert not by["att004"].get(runner_shared.NEEDS_INPUT_KEY)
    assert by["dep005"]["status"] == "queued"


@pytest.mark.parametrize("module", [oc_runipd, agy_runipd], ids=["oc", "agy"])
def test_unattended_still_holds_it_without_spending_a_turn(
    tmp_path: Path, module: Any
) -> None:
    repo = _attended_repo(tmp_path)
    for interactive, extra in ((False, []), (True, ["--unattended"])):
        state = _freeze(
            module, repo, ["att004", "pln005"], interactive=interactive, extra=extra
        )
        by = {e["id6"]: e for e in state["queue"]}
        assert by["att004"]["status"] == "not-run", extra
        assert by["att004"]["refusal"]["code"] == runner_shared.ATTENDED_REQUIRED_CODE
        assert "interactive session" in by["att004"]["refusal"]["remedy"]


def test_dispatch_time_check_holds_when_the_terminal_is_gone(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    item: dict[str, Any] = {
        "id6": "att004",
        "action": "execute",
        "status": "queued",
        runner_shared.ATTENDED_KEY: True,
    }
    state: dict[str, Any] = {"options": {}, "queue": [item]}
    with mock.patch.object(term, "is_interactive", return_value=False):
        held = runner_shared.hold_attended_if_unattended(
            run_dir,
            state,
            item,
            save_state=lambda *a: None,
            append_jsonl=runner_shared.append_jsonl,
        )
    assert held and item["status"] == "not-run"
    assert item["refusal"]["code"] == runner_shared.ATTENDED_REQUIRED_CODE
    assert "attended-held" in (run_dir / "events.jsonl").read_text(encoding="utf-8")
    # At a terminal it is left for the interactive session.
    item2: dict[str, Any] = {
        "id6": "x",
        "action": "execute",
        "status": "queued",
        runner_shared.ATTENDED_KEY: True,
    }
    with mock.patch.object(term, "is_interactive", return_value=True):
        assert not runner_shared.hold_attended_if_unattended(
            run_dir,
            state,
            item2,
            save_state=lambda *a: None,
            append_jsonl=runner_shared.append_jsonl,
        )


def test_resume_requeue_re_marks_a_held_attended_item() -> None:
    item: dict[str, Any] = {"id6": "a", "status": "not-run"}
    runner_shared._freeze_attended_hold(item)
    runner_shared.remark_attended_on_requeue(item)
    assert item[runner_shared.ATTENDED_KEY] is True
    other: dict[str, Any] = {"id6": "b", "status": "not-run"}
    runner_shared.remark_attended_on_requeue(other)
    assert runner_shared.ATTENDED_KEY not in other


# --- the runners: the attended turn itself -----------------------------------------------------------


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_attended_turn_runs_interactively_and_is_scored_normally(
    tmp_path: Path, runner_name: str
) -> None:
    from tests.test_run_proposal_channel import _create_plan_file, _create_test_repo

    repo = _create_test_repo(tmp_path)
    plan_file = _create_plan_file(repo, "att009")
    fake = _fake_agent(tmp_path)
    record = tmp_path / "rec.json"
    run_dir = repo / ".aw" / "records" / "runs" / f"run-attended-{runner_name}"
    for sub in ("outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "id6": "att009",
        "setid": "testset",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file),
        "attempts": [],
        runner_shared.ATTENDED_KEY: True,
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": f"run-attended-{runner_name}",
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": False,
            "output_mode": "quiet",
        },
    }
    module = oc_runipd if runner_name == "oc" else agy_runipd
    state["options"]["opencode" if runner_name == "oc" else "agy"] = str(fake)
    payload = {
        "disposition": "executed",
        "defect_report": {"state": "none-found", "findings": []},
        "pushed": False,
    }
    with mock.patch.dict(
        os.environ,
        {"FAKE_RECORD": str(record), "FAKE_PAYLOAD_JSON": json.dumps(payload)},
    ), coordinator_role():
        module.execute_item(run_dir, state, item, recovery=False)

    rec = json.loads(record.read_text(encoding="utf-8"))
    # Launched in its INTERACTIVE form, not the headless one.
    if runner_name == "oc":
        assert rec["argv"][0] == "mini" and rec["argv"][1] == "--prompt"
    else:
        assert rec["argv"][0] == "--prompt-interactive" and "-p" not in rec["argv"]
    assert "Execute plan att009" in " ".join(rec["argv"])
    assert rec["id6"] == "att009"
    # Scored by the normal post-turn path from the outcome the session wrote.
    assert item["status"] == "executed", item.get("refusal")
    events = (run_dir / "events.jsonl").read_text(encoding="utf-8")
    assert "attended-session-start" in events and "attended-session-end" in events


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_attended_turn_nonzero_empty_exit_fails_without_val_err_or_retry(
    tmp_path: Path, runner_name: str
) -> None:
    """A non-zero empty attended-session exit fails safely immediately without fail-verify or retry."""
    from tests.test_run_proposal_channel import _create_plan_file, _create_test_repo

    repo = _create_test_repo(tmp_path)
    plan_file = _create_plan_file(repo, "att010")
    fake = support.make_fake_executable(
        tmp_path / f"fake_fail_{runner_name}",
        "#!/usr/bin/env python3\nimport sys\nsys.exit(1)\n",
    )
    run_dir = repo / ".aw" / "records" / "runs" / f"run-attended-fail-{runner_name}"
    for sub in ("outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "id6": "att010",
        "setid": "testset",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file),
        "attempts": [],
        runner_shared.ATTENDED_KEY: True,
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": f"run-attended-fail-{runner_name}",
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": False,
            "retry_budget": 2,
            "output_mode": "quiet",
        },
    }
    module = oc_runipd if runner_name == "oc" else agy_runipd
    state["options"]["opencode" if runner_name == "oc" else "agy"] = str(fake)

    with coordinator_role():
        module.execute_item(run_dir, state, item, recovery=False)

    assert item["status"] == "failed-safely"
    assert item["refusal"]["code"] == "attended-session-failed"
    assert len(item["attempts"]) == 1
    assert item["attempts"][0]["attended_session_failed"] is True
    assert item["attempts"][0]["disposition"] == "failed-safely"
    assert not item.get(runner_shared.TURN_RETRY_COUNT_KEY)
    events = (run_dir / "events.jsonl").read_text(encoding="utf-8")
    assert "attended-session-failed" in events
    assert "ipd-silent-turn" not in events
    assert "ipd-turn-retry" not in events


# --- main_checkout: required non-isolated execution and aw work begin parity (fixisolrunner 32gob-zos43) ---


def _repo_with_plan(
    tmp_path: Path,
    *,
    id6: str = "mc0001",
    attended: str | None = "required",
    main_checkout: str | None = None,
    local_inputs: list[str] | None = None,
) -> tuple[Path, Path]:
    from tests.test_freeze_time_refusal import _init_repo

    repo = _init_repo(tmp_path)
    gitignore = repo / ".gitignore"
    gitignore.write_text(
        gitignore.read_text(encoding="utf-8") + ".aw/records/history.jsonl\n",
        encoding="utf-8",
    )
    extra: dict[str, Any] = {}
    if attended is not None:
        extra["attended"] = attended
    if main_checkout is not None:
        extra["main_checkout"] = main_checkout
    if local_inputs is not None:
        extra["local_inputs"] = local_inputs
    plan_path = RecordBuilder(repo).plan(
        id6=id6,
        title=f"Plan {id6}",
        when="2026-12-09",
        set="demo",
        order=1,
        slug="plan",
        status="approved",
        readiness="go-pending-approval",
        approval="2026-12-09, test",
        scope_paths="README.md",
        work_kind="feature",
        history=[
            "- 2026-12-09 approved (tester): approved",
            "- 2026-12-09 /plan-review (tester): APPROVE",
        ],
        **extra,
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "plan"], cwd=repo, check=True)
    return repo, plan_path


def _hold_peer_driver_lock(repo: Path):
    """Context manager holding a real flock on a peer run directory's driver.lock."""
    import contextlib

    from agent_workflows import platform_lock

    @contextlib.contextmanager
    def _ctx():
        peer_dir = runner_shared.state_root(repo) / "run-20261210T010000Z-99999"
        peer_dir.mkdir(parents=True, exist_ok=True)
        lock_file = peer_dir / "driver.lock"
        lock_file.write_text(
            "pid=99999 started=2026-12-10T01:00:00Z\n", encoding="utf-8"
        )
        fcntl_mod = platform_lock.posix_primitive()
        assert fcntl_mod is not None
        fd = os.open(str(lock_file), os.O_RDWR)
        try:
            fcntl_mod.flock(fd, fcntl_mod.LOCK_EX | fcntl_mod.LOCK_NB)
            yield peer_dir
        finally:
            try:
                fcntl_mod.flock(fd, fcntl_mod.LOCK_UN)
            finally:
                os.close(fd)

    return _ctx()


def _inspecting_fake_agent(tmp_path: Path, name: str = "fake_inspect") -> Path:
    """Fake interactive agent that records cwd, prompt text, and optional gitignored file content."""
    return support.make_fake_executable(
        tmp_path / name,
        """#!/usr/bin/env python3
import json, os, re, sys
from pathlib import Path
cwd = Path(os.getcwd())
read_target = os.environ.get("FAKE_READ_REL", "")
read_content = None
if read_target:
    target = cwd / read_target
    if target.is_file():
        read_content = target.read_text(encoding="utf-8")
text = " ".join(sys.argv[1:])
m = re.search(r"The full runner prompt is in (\\S+?)\\.?$", text)
prompt_text = ""
if m and Path(m.group(1)).is_file():
    prompt_text = Path(m.group(1)).read_text(encoding="utf-8")
    out = re.search(r"Required JSON outcome: (\\S+)", prompt_text)
    if out:
        p = Path(out.group(1))
        if not p.is_absolute():
            p = cwd / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(os.environ.get("FAKE_PAYLOAD_JSON", "{}"), encoding="utf-8")
rec = {
    "argv": sys.argv[1:],
    "cwd": str(cwd),
    "prompt": prompt_text,
    "read_content": read_content,
}
Path(os.environ["FAKE_RECORD"]).write_text(json.dumps(rec), encoding="utf-8")
sys.exit(int(os.environ.get("FAKE_EXIT", "0")))
""",
    )


@pytest.mark.parametrize("module", [oc_runipd, agy_runipd], ids=["oc", "agy"])
def test_queue_freeze_records_main_checkout_and_local_inputs_and_preserves_on_requeue(
    tmp_path: Path, module: Any
) -> None:
    repo, _ = _repo_with_plan(
        tmp_path,
        id6="mc0010",
        attended="required",
        main_checkout="required",
        local_inputs=[".aw/records/history.jsonl"],
    )
    # Interactive freeze records ATTENDED_KEY, MAIN_CHECKOUT_KEY, and LOCAL_INPUTS_KEY.
    st_int = _freeze(module, repo, ["mc0010"], interactive=True)
    entry_int = st_int["queue"][0]
    assert entry_int[runner_shared.ATTENDED_KEY] is True
    assert entry_int[runner_shared.MAIN_CHECKOUT_KEY] is True
    assert entry_int[runner_shared.LOCAL_INPUTS_KEY] == [".aw/records/history.jsonl"]

    # Unattended freeze holds attended, yet still preserves MAIN_CHECKOUT_KEY and LOCAL_INPUTS_KEY.
    st_held = _freeze(module, repo, ["mc0010"], interactive=False)
    entry_held = st_held["queue"][0]
    assert entry_held["status"] == "not-run"
    assert entry_held[runner_shared.MAIN_CHECKOUT_KEY] is True
    assert entry_held[runner_shared.LOCAL_INPUTS_KEY] == [".aw/records/history.jsonl"]

    # Dispatch-time hold strips ATTENDED_KEY but keeps MAIN_CHECKOUT_KEY; requeue restores ATTENDED_KEY.
    run_dir = tmp_path / f"run-requeue-{module.__name__.split('.')[-1]}"
    run_dir.mkdir(parents=True, exist_ok=True)
    with mock.patch.object(term, "is_interactive", return_value=False):
        held = runner_shared.hold_attended_if_unattended(
            run_dir,
            {"options": {}, "queue": [entry_int]},
            entry_int,
            save_state=lambda *a: None,
            append_jsonl=runner_shared.append_jsonl,
        )
    assert held is True
    assert entry_int[runner_shared.MAIN_CHECKOUT_KEY] is True
    runner_shared.remark_attended_on_requeue(entry_int)
    assert entry_int[runner_shared.ATTENDED_KEY] is True
    assert entry_int[runner_shared.MAIN_CHECKOUT_KEY] is True


@pytest.mark.parametrize("module", [oc_runipd, agy_runipd], ids=["oc", "agy"])
def test_queue_freeze_records_local_inputs_on_unattended_plan(
    tmp_path: Path, module: Any
) -> None:
    repo, _ = _repo_with_plan(
        tmp_path,
        id6="li0011",
        attended=None,
        main_checkout=None,
        local_inputs=[
            ".aw/records/history.jsonl",
            ".aw/state/durable/migrations/m0001/descriptions.jsonl",
        ],
    )
    state = _freeze(module, repo, ["li0011"], interactive=False)
    entry = state["queue"][0]
    assert entry["status"] == "queued"
    assert not entry.get(runner_shared.ATTENDED_KEY)
    assert not entry.get(runner_shared.MAIN_CHECKOUT_KEY)
    assert entry[runner_shared.LOCAL_INPUTS_KEY] == [
        ".aw/records/history.jsonl",
        ".aw/state/durable/migrations/m0001/descriptions.jsonl",
    ]


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_main_checkout_required_runs_non_isolated_in_repo_root(
    tmp_path: Path, runner_name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, plan_file = _repo_with_plan(
        tmp_path,
        id6="mc0020",
        attended="required",
        main_checkout="required",
    )
    gitignored_file = repo / ".aw" / "records" / "history.jsonl"
    gitignored_file.parent.mkdir(parents=True, exist_ok=True)
    gitignored_file.write_text('{"event":"from-main-checkout"}\n', encoding="utf-8")

    fake = _inspecting_fake_agent(tmp_path, f"fake_mc_{runner_name}")
    record = tmp_path / f"rec_mc_{runner_name}.json"
    run_dir = runner_shared.state_root(repo) / f"run-mc-{runner_name}"
    for sub in ("outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "id6": "mc0020",
        "setid": "demo",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file.relative_to(repo)),
        "attempts": [],
        runner_shared.ATTENDED_KEY: True,
        runner_shared.MAIN_CHECKOUT_KEY: True,
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": f"run-mc-{runner_name}",
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": True,
            "isolate_execute": True,
            "output_mode": "quiet",
        },
    }
    module = oc_runipd if runner_name == "oc" else agy_runipd
    state["options"]["opencode" if runner_name == "oc" else "agy"] = str(fake)
    payload = {
        "disposition": "partial",
        "summary": "read main-checkout gitignored file",
        "defect_report": {"state": "none-found", "findings": []},
        "pushed": False,
    }
    with mock.patch.dict(
        os.environ,
        {
            "FAKE_RECORD": str(record),
            "FAKE_PAYLOAD_JSON": json.dumps(payload),
            "FAKE_READ_REL": ".aw/records/history.jsonl",
        },
    ), coordinator_role():
        module.execute_item(run_dir, state, item, recovery=False)

    rec = json.loads(record.read_text(encoding="utf-8"))
    assert Path(rec["cwd"]).resolve() == repo.resolve()
    assert not (repo / ".aw" / "worktrees" / "mc0020").exists()
    assert "## Work here" not in rec["prompt"]
    assert "ISOLATED GIT WORKTREE" not in rec["prompt"]
    assert rec["read_content"] == '{"event":"from-main-checkout"}\n'
    assert item["attempts"][0]["main_checkout_execution"] is True
    assert "worktree" not in item["attempts"][0]

    events = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    start_events = [e for e in events if e.get("event") == "attended-session-start"]
    assert len(start_events) == 1
    assert start_events[0]["isolated"] is False
    assert start_events[0]["main_checkout"] is True
    captured = capsys.readouterr()
    assert "(main checkout, non-isolated)" in captured.err


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_ordinary_attended_plan_remains_isolated_under_default_policy(
    tmp_path: Path, runner_name: str
) -> None:
    repo, plan_file = _repo_with_plan(
        tmp_path,
        id6="at0021",
        attended="required",
        main_checkout=None,
    )
    fake = _inspecting_fake_agent(tmp_path, f"fake_att_iso_{runner_name}")
    record = tmp_path / f"rec_att_iso_{runner_name}.json"
    run_dir = runner_shared.state_root(repo) / f"run-att-iso-{runner_name}"
    for sub in ("outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "id6": "at0021",
        "setid": "demo",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file.relative_to(repo)),
        "attempts": [],
        runner_shared.ATTENDED_KEY: True,
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": f"run-att-iso-{runner_name}",
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": True,
            "isolate_execute": True,
            "output_mode": "quiet",
        },
    }
    module = oc_runipd if runner_name == "oc" else agy_runipd
    state["options"]["opencode" if runner_name == "oc" else "agy"] = str(fake)
    payload = {
        "disposition": "partial",
        "summary": "ran in isolated worktree",
        "defect_report": {"state": "none-found", "findings": []},
        "pushed": False,
    }
    with mock.patch.dict(
        os.environ,
        {"FAKE_RECORD": str(record), "FAKE_PAYLOAD_JSON": json.dumps(payload)},
    ), coordinator_role():
        module.execute_item(run_dir, state, item, recovery=False)

    rec = json.loads(record.read_text(encoding="utf-8"))
    expected_wt = repo / ".aw" / "worktrees" / "at0021"
    assert Path(rec["cwd"]).resolve() == expected_wt.resolve()
    assert "## Work here" in rec["prompt"]
    assert "ISOLATED GIT WORKTREE" in rec["prompt"]
    events = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    start_events = [e for e in events if e.get("event") == "attended-session-start"]
    assert len(start_events) == 1
    assert start_events[0]["isolated"] is True
    assert start_events[0]["main_checkout"] is False


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_main_checkout_refuses_hardened_profile_before_launch(
    tmp_path: Path, runner_name: str
) -> None:
    repo, plan_file = _repo_with_plan(
        tmp_path,
        id6="mc0022",
        attended="required",
        main_checkout="required",
    )
    fake = _inspecting_fake_agent(tmp_path, f"fake_hard_{runner_name}")
    record = tmp_path / f"rec_hard_{runner_name}.json"
    run_dir = runner_shared.state_root(repo) / f"run-hard-{runner_name}"
    for sub in ("outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "id6": "mc0022",
        "setid": "demo",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file.relative_to(repo)),
        "attempts": [],
        runner_shared.ATTENDED_KEY: True,
        runner_shared.MAIN_CHECKOUT_KEY: True,
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": f"run-hard-{runner_name}",
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": True,
            "execution_profile": "hardened",
            "output_mode": "quiet",
        },
    }
    module = oc_runipd if runner_name == "oc" else agy_runipd
    state["options"]["opencode" if runner_name == "oc" else "agy"] = str(fake)
    with mock.patch.dict(os.environ, {"FAKE_RECORD": str(record)}), coordinator_role():
        module.execute_item(run_dir, state, item, recovery=False)

    assert not record.exists()
    assert item["status"] == "fail-gate"
    assert item["refusal"]["code"] == runner_shared.MAIN_CHECKOUT_HARDENED_CODE
    events = (run_dir / "events.jsonl").read_text(encoding="utf-8")
    assert "main-checkout-refused" in events


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_main_checkout_refuses_active_peer_driver_before_launch(
    tmp_path: Path, runner_name: str
) -> None:
    repo, plan_file = _repo_with_plan(
        tmp_path,
        id6="mc0023",
        attended="required",
        main_checkout="required",
    )
    fake = _inspecting_fake_agent(tmp_path, f"fake_peer_{runner_name}")
    record = tmp_path / f"rec_peer_{runner_name}.json"
    run_dir = runner_shared.state_root(repo) / f"run-peer-{runner_name}"
    for sub in ("outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "id6": "mc0023",
        "setid": "demo",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file.relative_to(repo)),
        "attempts": [],
        runner_shared.ATTENDED_KEY: True,
        runner_shared.MAIN_CHECKOUT_KEY: True,
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": f"run-peer-{runner_name}",
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": True,
            "output_mode": "quiet",
        },
    }
    module = oc_runipd if runner_name == "oc" else agy_runipd
    state["options"]["opencode" if runner_name == "oc" else "agy"] = str(fake)
    with _hold_peer_driver_lock(repo), mock.patch.dict(
        os.environ, {"FAKE_RECORD": str(record)}
    ), coordinator_role():
        module.execute_item(run_dir, state, item, recovery=False)

    assert not record.exists()
    assert item["status"] == "fail-gate"
    assert item["refusal"]["code"] == runner_shared.MAIN_CHECKOUT_PEER_ACTIVE_CODE
    assert "run-20261210T010000Z-99999" in item["refusal"]["reason"]
    events = (run_dir / "events.jsonl").read_text(encoding="utf-8")
    assert "main-checkout-refused" in events


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_main_checkout_enforces_clean_tracked_base_even_when_self_finalize_false(
    tmp_path: Path, runner_name: str
) -> None:
    repo, plan_file = _repo_with_plan(
        tmp_path,
        id6="mc0024",
        attended="required",
        main_checkout="required",
    )
    (repo / "README.md").write_text("dirty tracked edit\n", encoding="utf-8")
    fake = _inspecting_fake_agent(tmp_path, f"fake_dirty_{runner_name}")
    record = tmp_path / f"rec_dirty_{runner_name}.json"
    run_dir = runner_shared.state_root(repo) / f"run-dirty-{runner_name}"
    for sub in ("outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "id6": "mc0024",
        "setid": "demo",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file.relative_to(repo)),
        "attempts": [],
        runner_shared.ATTENDED_KEY: True,
        runner_shared.MAIN_CHECKOUT_KEY: True,
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": f"run-dirty-{runner_name}",
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": False,
            "output_mode": "quiet",
        },
    }
    module = oc_runipd if runner_name == "oc" else agy_runipd
    state["options"]["opencode" if runner_name == "oc" else "agy"] = str(fake)
    with mock.patch.dict(os.environ, {"FAKE_RECORD": str(record)}), coordinator_role():
        module.execute_item(run_dir, state, item, recovery=False)

    assert not record.exists()
    assert item["status"] == "fail-gate"
    assert "README.md" in item["attempts"][0].get("clean_base_dirty_paths", [])
    events = (run_dir / "events.jsonl").read_text(encoding="utf-8")
    assert "clean-base-refused" in events


def test_work_begin_main_checkout_runs_in_repo_and_enforces_guards(
    tmp_path: Path,
) -> None:
    repo, _ = _repo_with_plan(
        tmp_path,
        id6="mc0030",
        attended="required",
        main_checkout="required",
    )
    # Gitignored files in main checkout do NOT block main-checkout execution.
    hist = repo / ".aw" / "records" / "history.jsonl"
    hist.parent.mkdir(parents=True, exist_ok=True)
    hist.write_text('{"k":1}\n', encoding="utf-8")

    fake = _fake_agent(tmp_path)
    record = tmp_path / "rec_wb_mc.json"

    # Happy path: launches directly in repo, writes no worktree or lease.
    buf = io.StringIO()
    with mock.patch.object(term, "is_interactive", return_value=True), mock.patch.dict(
        os.environ, {"FAKE_RECORD": str(record)}
    ), redirect_stdout(buf):
        rc = cli.main(
            [
                "work",
                "begin",
                "mc0030",
                "--dir",
                str(repo),
                "--host",
                "opencode",
                "--host-bin",
                str(fake),
            ]
        )
    out = buf.getvalue()
    assert rc == 0, out
    rec = json.loads(record.read_text(encoding="utf-8"))
    assert Path(rec["cwd"]).resolve() == repo.resolve()
    assert not (repo / ".aw" / "worktrees" / "mc0030").exists()
    assert not (repo / ".aw" / "state" / "work" / "mc0030" / "work-lease.json").exists()
    assert "running directly in main checkout" in out
    assert "in main checkout" in out

    # Active peer driver refuses with exit 1 and launches nothing.
    record.unlink()
    buf_peer = io.StringIO()
    with _hold_peer_driver_lock(repo), mock.patch.object(
        term, "is_interactive", return_value=True
    ), mock.patch.dict(os.environ, {"FAKE_RECORD": str(record)}), redirect_stdout(
        buf_peer
    ):
        rc_peer = cli.main(
            [
                "work",
                "begin",
                "mc0030",
                "--dir",
                str(repo),
                "--host",
                "opencode",
                "--host-bin",
                str(fake),
            ]
        )
    assert rc_peer == 1
    assert not record.exists()
    assert "run-20261210T010000Z-99999" in buf_peer.getvalue()

    # Dirty tracked tree refuses with exit 1 and launches nothing.
    (repo / "README.md").write_text("dirty\n", encoding="utf-8")
    buf_dirty = io.StringIO()
    with mock.patch.object(term, "is_interactive", return_value=True), mock.patch.dict(
        os.environ, {"FAKE_RECORD": str(record)}
    ), redirect_stdout(buf_dirty):
        rc_dirty = cli.main(
            [
                "work",
                "begin",
                "mc0030",
                "--dir",
                str(repo),
                "--host",
                "opencode",
                "--host-bin",
                str(fake),
            ]
        )
    assert rc_dirty == 1
    assert not record.exists()
    assert "README.md" in buf_dirty.getvalue()


def test_work_begin_isolated_local_inputs_stages_and_refuses_missing_without_leak(
    tmp_path: Path,
) -> None:
    repo, _ = _repo_with_plan(
        tmp_path,
        id6="li0031",
        attended="required",
        main_checkout=None,
        local_inputs=[".aw/state/durable/migrations/m0001/descriptions.jsonl"],
    )
    fake = _fake_agent(tmp_path)
    record = tmp_path / "rec_wb_li.json"

    # Missing source: exits 2 before allocating any worktree or lease.
    buf_miss = io.StringIO()
    with mock.patch.object(term, "is_interactive", return_value=True), mock.patch.dict(
        os.environ, {"FAKE_RECORD": str(record)}
    ), redirect_stdout(buf_miss):
        rc_miss = cli.main(
            [
                "work",
                "begin",
                "li0031",
                "--dir",
                str(repo),
                "--host",
                "opencode",
                "--host-bin",
                str(fake),
            ]
        )
    assert rc_miss == 2
    assert not record.exists()
    assert not (repo / ".aw" / "worktrees" / "li0031").exists()
    assert not (repo / ".aw" / "state" / "work" / "li0031" / "work-lease.json").exists()
    assert "descriptions.jsonl" in buf_miss.getvalue()

    # Present source: allocates worktree and stages read-only copy + manifest.
    src = (
        repo
        / ".aw"
        / "state"
        / "durable"
        / "migrations"
        / "m0001"
        / "descriptions.jsonl"
    )
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_text('{"id":"x","desc":"ok"}\n', encoding="utf-8")

    buf_ok = io.StringIO()
    with mock.patch.object(term, "is_interactive", return_value=True), mock.patch.dict(
        os.environ, {"FAKE_RECORD": str(record)}
    ), redirect_stdout(buf_ok):
        rc_ok = cli.main(
            [
                "work",
                "begin",
                "li0031",
                "--dir",
                str(repo),
                "--host",
                "opencode",
                "--host-bin",
                str(fake),
            ]
        )
    assert rc_ok == 0, buf_ok.getvalue()
    wt = repo / ".aw" / "worktrees" / "li0031"
    staged = (
        wt / ".aw" / "state" / "durable" / "migrations" / "m0001" / "descriptions.jsonl"
    )
    assert staged.is_file()
    assert staged.read_text(encoding="utf-8") == '{"id":"x","desc":"ok"}\n'
    assert (staged.stat().st_mode & 0o777) == 0o444
    assert (wt / ".aw" / "state" / "local-inputs-staged.json").is_file()
    rec = json.loads(record.read_text(encoding="utf-8"))
    assert Path(rec["cwd"]).resolve() == wt.resolve()

"""Behavioral tests for `--retry-incomplete` continuation hints and no-op bare `resume` notices (IPD 32hiy-ben40)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import runner_shared
from agent_workflows.runners import (
    agy as agy_runipd,
    codex as codex_runipd,
    kiro as kiro_runipd,
    oc as oc_runipd,
)

pytestmark = pytest.mark.core


def _base_state(
    queue: list[Any],
    *,
    repo: str = "/repo",
    run_id: str = "run-20261209T000000Z-10001",
    host: str = "agy",
    model: str = "claude-opus-5-5-high",
    set_sessions: dict[str, str] | None = None,
) -> dict[str, Any]:
    driver_ids = {
        "agy": runner_shared.AGY_HOST_LABELS.id,
        "oc": runner_shared.OC_HOST_LABELS.id,
        "codex": runner_shared.CODEX_HOST_LABELS.id,
        "kiro": runner_shared.KIRO_HOST_LABELS.id,
    }
    return {
        "schema_version": 1,
        "repo": repo,
        "run_id": run_id,
        "driver": {
            "id": driver_ids[host],
            "path": f"/tmp/{host}.py",
            "sha256": "abc123",
        },
        "set_sessions": {} if set_sessions is None else dict(set_sessions),
        "options": {
            "model": model,
            "explicit_model": model,
            "auto": True,
            "validate": True,
            "no_verify": False,
        },
        "queue": queue,
    }


def _item(
    id6: str,
    status: str,
    *,
    position: int = 1,
    action: str = "execute",
    setid: str = "demo",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "position": position,
        "id6": id6,
        "setid": setid,
        "order": position,
        "slug": f"item-{id6}",
        "plan_path": f".aw/records/plans/pending/20261209-demo-0{position}-{id6}-item.ipd.md",
        "action": action,
        "status": status,
        "attempts": [{"number": 1}] if status not in ("queued", "not-run") else [],
    }
    if extra:
        entry.update(extra)
    return entry


def _write_run_state(
    tmp_path: Path,
    queue: list[Any],
    *,
    run_id: str = "run-20261209T000000Z-10001",
    host: str = "agy",
    model: str = "claude-opus-5-5-high",
) -> Path:
    run_dir = tmp_path / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    state = _base_state(
        queue,
        repo=str(tmp_path),
        run_id=run_id,
        host=host,
        model=model,
    )
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
    return run_dir


# ---------------------------------------------------------------------------
# E-01: RETRY_INCOMPLETE_STATUSES, ResumeQueueSummary, classify_resume_queue
# ---------------------------------------------------------------------------


def test_classify_resume_queue_retry_only_statuses_and_sorted_breakdown() -> None:
    expected_21 = frozenset(
        {
            "interrupted",
            "substantially-complete",
            "partial",
            "failed-safely",
            "blocked",
            "dependency-blocked",
            "fail-gate",
            "fail-begin",
            "fail-lane",
            "fail-verify",
            "fail-depend",
            "fail-merge",
            "not-run",
            "failed",
            "integration-blocked",
            "merge-conflict",
            "integration-deferred",
            "merge-needs-human",
            "merge-refused",
            "merge-retry",
            "merge-unchecked",
        }
    )
    assert runner_shared.RETRY_INCOMPLETE_STATUSES == expected_21

    state = _base_state(
        [
            _item("aaa111", "executed", position=1),
            _item("bbb222", " Fail-Gate ", position=2),
            _item("ccc333", "fail-depend", position=3),
            _item("ddd444", "fail-gate", position=4),
        ]
    )
    summary = runner_shared.classify_resume_queue(state)
    assert isinstance(summary, runner_shared.ResumeQueueSummary)
    assert summary.bare_runnable_count == 0
    assert summary.retryable_incomplete_count == 3
    assert summary.retryable_by_status == (("fail-depend", 1), ("fail-gate", 2))
    assert summary.needs_retry_incomplete is True


@pytest.mark.parametrize(
    "bare_status",
    [
        "queued",
        "not-run",
        "running",
        "interrupted",
        "integration-deferred",
        runner_shared.INTEGRATION_DEFERRED_STATUS,
        "awaiting-human",
    ],
)
def test_classify_resume_queue_bare_runnable_statuses_disable_retry_hint(
    bare_status: str,
) -> None:
    state = _base_state(
        [
            _item("aaa111", bare_status, position=1),
            _item("bbb222", "fail-gate", position=2),
        ]
    )
    summary = runner_shared.classify_resume_queue(state)
    assert summary.bare_runnable_count == 1
    assert summary.retryable_incomplete_count == 1
    assert summary.retryable_by_status == (("fail-gate", 1),)
    assert summary.needs_retry_incomplete is False


def test_classify_resume_queue_skip_review_and_non_retryable_entries() -> None:
    # Skipped items (even with status not-run or failed) and succeeded review items are ignored.
    state_skip_and_fail = _base_state(
        [
            _item("aaa111", "not-run", position=1, action="skip"),
            _item("bbb222", "executed", position=2, action="skip"),
            _item("ccc333", "failed", position=3, action="skip"),
            _item("ddd444", "reviewed", position=4, action="review"),
            _item("eee555", "fail-gate", position=5, action="execute"),
        ]
    )
    summary = runner_shared.classify_resume_queue(state_skip_and_fail)
    assert summary.bare_runnable_count == 0
    assert summary.retryable_incomplete_count == 1
    assert summary.retryable_by_status == (("fail-gate", 1),)
    assert summary.needs_retry_incomplete is True

    # A `reviewed` execute item awaits human approval, not `--retry-incomplete`.
    state_reviewed_execute = _base_state(
        [_item("fff666", "reviewed", position=1, action="execute")]
    )
    summary_rev = runner_shared.classify_resume_queue(state_reviewed_execute)
    assert summary_rev.bare_runnable_count == 0
    assert summary_rev.retryable_incomplete_count == 0
    assert summary_rev.retryable_by_status == ()
    assert summary_rev.needs_retry_incomplete is False


def test_classify_resume_queue_indeterminate_and_malformed_entries() -> None:
    indeterminate_item = _item(
        "ind111",
        "interrupted",
        position=1,
        extra={"stopped": {"certainty": "indeterminate", "level": 4}},
    )
    summary_ind = runner_shared.classify_resume_queue(_base_state([indeterminate_item]))
    assert summary_ind.bare_runnable_count == 0
    assert summary_ind.retryable_incomplete_count == 0
    assert summary_ind.retryable_by_status == ()
    assert summary_ind.needs_retry_incomplete is False

    # Malformed entries and non-list queues fail closed without raising.
    summary_mixed_bad = runner_shared.classify_resume_queue(
        _base_state(["not-a-mapping", None, 42, _item("ok1111", "fail-depend")])
    )
    assert summary_mixed_bad.bare_runnable_count == 0
    assert summary_mixed_bad.retryable_incomplete_count == 1
    assert summary_mixed_bad.needs_retry_incomplete is True

    for bad_state in (
        {"queue": "not-a-list"},
        {"queue": None},
        {"queue": {"a": 1}},
        {"queue": ["not-a-mapping"]},
    ):
        bad_summary = runner_shared.classify_resume_queue(bad_state)
        assert bad_summary == runner_shared.ResumeQueueSummary(0, 0, ())
        assert bad_summary.needs_retry_incomplete is False


# ---------------------------------------------------------------------------
# E-02: render_continuation_hint across all hosts
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("driver_mod", "expected_prefix"),
    [
        (agy_runipd, "aw agy run"),
        (oc_runipd, "aw oc run"),
        (codex_runipd, "aw codex run"),
        (kiro_runipd, "aw kiro run"),
    ],
)
def test_continuation_hint_emits_retry_incomplete_for_all_hosts(
    driver_mod: Any, expected_prefix: str
) -> None:
    state = _base_state(
        [
            _item("aaa111", "executed", position=1),
            _item("bbb222", "fail-gate", position=2),
            _item("ccc333", "fail-depend", position=3),
        ],
        repo="/repo",
        run_id="run-fail-only",
    )
    hint = driver_mod.render_continuation_hint(state, Path("/tmp/run-fail-only"))
    assert "To retry failed or blocked items in this run:" in hint
    assert (
        f"  {expected_prefix} resume --repo /repo run-fail-only --retry-incomplete"
        in hint
    )
    assert "To resume this run:" not in hint
    assert "aw runs" not in hint


def test_continuation_hint_preserves_explicit_driver_cmd_override() -> None:
    state = _base_state(
        [_item("bbb222", "fail-gate", position=1)],
        repo="/repo",
        run_id="run-custom-cmd",
    )
    hint = oc_runipd.render_continuation_hint(
        state, Path("/tmp/run-custom-cmd"), driver_cmd="aw oc runipd"
    )
    assert "To retry failed or blocked items in this run:" in hint
    assert (
        "  aw oc runipd resume --repo /repo run-custom-cmd --retry-incomplete" in hint
    )


@pytest.mark.parametrize(
    ("driver_mod", "expected_prefix"),
    [
        (agy_runipd, "aw agy run"),
        (oc_runipd, "aw oc run"),
    ],
)
@pytest.mark.parametrize("bare_status", ["queued", "not-run"])
def test_continuation_hint_omits_retry_incomplete_when_bare_runnable_remains(
    driver_mod: Any, expected_prefix: str, bare_status: str
) -> None:
    state = _base_state(
        [
            _item("aaa111", bare_status, position=1),
            _item("bbb222", "fail-gate", position=2),
        ],
        repo="/repo",
        run_id="run-mixed",
    )
    hint = driver_mod.render_continuation_hint(state, Path("/tmp/run-mixed"))
    assert "To resume this run:" in hint
    assert f"  {expected_prefix} resume --repo /repo run-mixed" in hint
    assert "--retry-incomplete" not in hint
    assert "To retry failed or blocked items in this run:" not in hint


def test_continuation_hint_skip_not_run_alongside_fail_gate_emits_retry_incomplete() -> (
    None
):
    state = _base_state(
        [
            _item("aaa111", "not-run", position=1, action="skip"),
            _item("bbb222", "fail-gate", position=2, action="execute"),
        ],
        repo="/repo",
        run_id="run-skip-and-fail",
    )
    for driver_mod, prefix in ((agy_runipd, "aw agy run"), (oc_runipd, "aw oc run")):
        hint = driver_mod.render_continuation_hint(
            state, Path("/tmp/run-skip-and-fail")
        )
        assert "To retry failed or blocked items in this run:" in hint
        assert (
            f"  {prefix} resume --repo /repo run-skip-and-fail --retry-incomplete"
            in hint
        )


def test_continuation_hint_all_success_and_excluded_states() -> None:
    all_ok_state = _base_state(
        [
            _item("aaa111", "executed", position=1, action="execute"),
            _item("bbb222", "reviewed", position=2, action="review"),
            _item("ccc333", "not-run", position=3, action="skip"),
        ],
        repo="/repo",
        run_id="run-all-ok",
    )
    for driver_mod in (agy_runipd, oc_runipd, codex_runipd, kiro_runipd):
        hint = driver_mod.render_continuation_hint(
            all_ok_state, Path("/tmp/run-all-ok")
        )
        assert "To inspect run summary:" in hint
        assert "  aw runs run-all-ok" in hint
        assert "resume" not in hint
        assert "--retry-incomplete" not in hint

    excluded_queues: list[list[Any]] = [
        [_item("rev111", "reviewed", action="execute")],
        [
            _item(
                "ind111",
                "interrupted",
                extra={"stopped": {"certainty": "indeterminate", "level": 4}},
            )
        ],
        [_item("int111", "interrupted")],
        [_item("def111", "integration-deferred")],
        [_item("def222", runner_shared.INTEGRATION_DEFERRED_STATUS)],
        [_item("awh111", "awaiting-human")],
        ["not-a-mapping"],
    ]
    for queue in excluded_queues:
        state = _base_state(queue, repo="/repo", run_id="run-excl")
        hint = oc_runipd.render_continuation_hint(state, Path("/tmp/run-excl"))
        assert "To resume this run:" in hint
        assert "  aw oc run resume --repo /repo run-excl" in hint
        assert "--retry-incomplete" not in hint


# ---------------------------------------------------------------------------
# E-03: format_noop_resume_notice and end-to-end no-op bare `resume`
# ---------------------------------------------------------------------------


def test_noop_resume_notice_formatting_and_model_quoting() -> None:
    state = _base_state(
        [
            _item("aaa111", "executed", position=1),
            _item("bbb222", "fail-gate", position=2),
            _item("ccc333", "fail-depend", position=3),
        ],
        repo="/repo",
        run_id="run-noop-fmt",
    )
    for labels, expected_cmd in (
        (runner_shared.AGY_HOST_LABELS, "aw agy run"),
        (runner_shared.OC_HOST_LABELS, "aw oc run"),
        (runner_shared.CODEX_HOST_LABELS, "aw codex run"),
        (runner_shared.KIRO_HOST_LABELS, "aw kiro run"),
    ):
        notice = runner_shared.format_noop_resume_notice(
            state, Path("/tmp/run-noop-fmt"), labels=labels
        )
        assert notice is not None
        assert "Notice:" in notice
        assert "0 queued items remain" in notice
        assert (
            "2 failed, blocked, or incomplete items (1 fail-depend, 1 fail-gate)"
            in notice
        )
        assert (
            "Bare `resume` does not re-queue failed, blocked, or incomplete items."
            in notice
        )
        assert (
            f"  {expected_cmd} resume --repo /repo run-noop-fmt --retry-incomplete"
            in notice
        )
        assert "--model" not in notice

    # Single-item wording and plain model override (no shell quotes needed).
    single_state = _base_state(
        [_item("bbb222", "fail-gate", position=1)],
        repo="/repo",
        run_id="run-single",
    )
    notice_plain = runner_shared.format_noop_resume_notice(
        single_state,
        Path("/tmp/run-single"),
        labels=runner_shared.AGY_HOST_LABELS,
        model_override="gemini-4-neon-high",
    )
    assert notice_plain is not None
    assert "1 failed, blocked, or incomplete item (1 fail-gate)" in notice_plain
    assert (
        "  aw agy run resume --repo /repo run-single --retry-incomplete --model gemini-4-neon-high"
        in notice_plain
    )

    # Model override containing spaces requires shell quoting.
    notice_quoted = runner_shared.format_noop_resume_notice(
        single_state,
        Path("/tmp/run-single"),
        labels=runner_shared.OC_HOST_LABELS,
        model_override="provider/model with space",
    )
    assert notice_quoted is not None
    assert (
        "  aw oc run resume --repo /repo run-single --retry-incomplete --model 'provider/model with space'"
        in notice_quoted
    )

    # Whitespace-only model override is ignored.
    notice_blank = runner_shared.format_noop_resume_notice(
        single_state,
        Path("/tmp/run-single"),
        labels=runner_shared.OC_HOST_LABELS,
        model_override="   ",
    )
    assert notice_blank is not None
    assert "--model" not in notice_blank

    # Returns None when runnable items remain or all items succeeded.
    assert (
        runner_shared.format_noop_resume_notice(
            _base_state(
                [
                    _item("a1", "queued", position=1),
                    _item("b2", "fail-gate", position=2),
                ]
            ),
            Path("/tmp/x"),
            labels=runner_shared.AGY_HOST_LABELS,
        )
        is None
    )
    assert (
        runner_shared.format_noop_resume_notice(
            _base_state([_item("a1", "executed", position=1)]),
            Path("/tmp/x"),
            labels=runner_shared.OC_HOST_LABELS,
        )
        is None
    )


@pytest.mark.parametrize(
    ("driver_mod", "host", "expected_cmd"),
    [
        (agy_runipd, "agy", "aw agy run"),
        (oc_runipd, "oc", "aw oc run"),
    ],
)
def test_noop_resume_end_to_end_agy_and_oc_main(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    driver_mod: Any,
    host: str,
    expected_cmd: str,
) -> None:
    run_id = f"run-20261209T010101Z-{host}"
    run_dir = _write_run_state(
        tmp_path,
        [
            _item("aaa111", "executed", position=1),
            _item("bbb222", "fail-gate", position=2),
            _item("ccc333", "fail-depend", position=3),
        ],
        run_id=run_id,
        host=host,
    )
    dispatched: list[str] = []

    def fake_execute_item(
        rd: Path, st: dict[str, Any], it: dict[str, Any], **kw: Any
    ) -> None:
        dispatched.append(str(it["id6"]))

    with (
        mock.patch.object(driver_mod, "install_stop_triggers"),
        mock.patch.object(driver_mod, "execute_item", side_effect=fake_execute_item),
    ):
        rc = driver_mod.main(["resume", str(run_dir), "--repo", str(tmp_path)])

    out = capsys.readouterr()
    assert rc != 0
    assert dispatched == []
    assert "0 queued items remain" in out.out
    assert (
        "2 failed, blocked, or incomplete items (1 fail-depend, 1 fail-gate)" in out.out
    )
    assert (
        "Bare `resume` does not re-queue failed, blocked, or incomplete items."
        in out.out
    )
    expected_retry = (
        f"{expected_cmd} resume --repo {tmp_path} {run_id} --retry-incomplete"
    )
    assert expected_retry in out.out
    assert "To retry failed or blocked items in this run:" in out.out


@pytest.mark.parametrize(
    ("driver_mod", "source_host", "model_override", "expected_cmd"),
    [
        (agy_runipd, "agy", "gemini-4-neon-high", "aw agy run"),
        (oc_runipd, "oc", "anthropic/claude-sonnet-4", "aw oc run"),
    ],
)
def test_noop_resume_end_to_end_preserves_model_override_and_switch_stderr(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    driver_mod: Any,
    source_host: str,
    model_override: str,
    expected_cmd: str,
) -> None:
    run_id = f"run-20261209T020202Z-{source_host}"
    run_dir = _write_run_state(
        tmp_path,
        [
            _item("aaa111", "executed", position=1),
            _item("bbb222", "fail-gate", position=2),
            _item("ccc333", "fail-depend", position=3),
        ],
        run_id=run_id,
        host=source_host,
        model="claude-opus-5-5-high",
    )
    with (
        mock.patch.object(driver_mod, "install_stop_triggers"),
        mock.patch.object(driver_mod, "execute_item") as exec_spy,
    ):
        rc = driver_mod.main(
            [
                "resume",
                str(run_dir),
                "--repo",
                str(tmp_path),
                "--model",
                model_override,
            ]
        )

    out = capsys.readouterr()
    assert rc != 0
    assert not exec_spy.called
    assert "resume switch:" in out.err
    assert "0 queued items remain" in out.out
    assert (
        f"{expected_cmd} resume --repo {tmp_path} {run_id} --retry-incomplete --model {model_override}"
        in out.out
    )


@pytest.mark.parametrize(
    ("driver_mod", "host", "model_override", "expected_cmd"),
    [
        (codex_runipd, "codex", "gpt-5-codex", "aw codex run"),
        (kiro_runipd, "kiro", "claude-sonnet-4", "aw kiro run"),
    ],
)
def test_noop_resume_codex_and_kiro_parity(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    driver_mod: Any,
    host: str,
    model_override: str,
    expected_cmd: str,
) -> None:
    run_id = f"run-20261209T030303Z-{host}"
    run_dir = _write_run_state(
        tmp_path,
        [
            _item("aaa111", "executed", position=1),
            _item("bbb222", "fail-gate", position=2),
        ],
        run_id=run_id,
        host=host,
    )
    with mock.patch.object(driver_mod, "execute_item") as exec_spy:
        rc = driver_mod.run_queue(
            run_dir,
            retry_incomplete=False,
            resuming=True,
            resume_model_override=model_override,
        )

    out = capsys.readouterr().out
    assert rc != 0
    assert not exec_spy.called
    assert "0 queued items remain" in out
    assert "1 failed, blocked, or incomplete item (1 fail-gate)" in out
    assert (
        f"{expected_cmd} resume --repo {tmp_path} {run_id} --retry-incomplete --model {model_override}"
        in out
    )


def test_noop_resume_silent_on_start_all_success_active_dispatch_and_retry_incomplete(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # (a) `start` path (resuming=False) never emits the no-op resume notice.
    start_dir = _write_run_state(
        tmp_path / "start_case",
        [
            _item("aaa111", "executed", position=1),
            _item("bbb222", "fail-gate", position=2),
        ],
        run_id="run-start-case",
        host="agy",
    )
    rc_start = agy_runipd.run_queue(start_dir, retry_incomplete=False)
    out_start = capsys.readouterr().out
    assert rc_start != 0
    assert "0 queued items remain" not in out_start
    assert "Bare `resume` does not re-queue" not in out_start
    assert "To retry failed or blocked items in this run:" in out_start

    # (b) Bare `resume` on an all-success run never emits the no-op resume notice.
    ok_dir = _write_run_state(
        tmp_path / "ok_case",
        [_item("aaa111", "executed", position=1)],
        run_id="run-ok-case",
        host="oc",
    )
    with mock.patch.object(oc_runipd, "install_stop_triggers"):
        rc_ok = oc_runipd.main(
            ["resume", str(ok_dir), "--repo", str(tmp_path / "ok_case")]
        )
    out_ok = capsys.readouterr().out
    assert rc_ok == 0
    assert "0 queued items remain" not in out_ok
    assert "To inspect run summary:" in out_ok
    assert "aw runs run-ok-case" in out_ok

    # (c) Bare `resume` that dispatches a queued item (even if that item fails) stays silent.
    dispatch_dir = _write_run_state(
        tmp_path / "dispatch_case",
        [
            _item("q11111", "queued", position=1),
            _item("f22222", "fail-depend", position=2),
        ],
        run_id="run-dispatch-case",
        host="agy",
    )
    seen_dispatch: list[str] = []

    def fail_on_dispatch(
        rd: Path, st: dict[str, Any], it: dict[str, Any], **kw: Any
    ) -> None:
        seen_dispatch.append(str(it["id6"]))
        it["status"] = "fail-gate"
        agy_runipd.save_state(rd, st)

    with (
        mock.patch.object(agy_runipd, "install_stop_triggers"),
        mock.patch.object(agy_runipd, "execute_item", side_effect=fail_on_dispatch),
        mock.patch.object(
            runner_shared, "skip_dispatch_if_already_landed", return_value=False
        ),
        mock.patch.object(
            runner_shared, "refuse_undispatchable_typed_entry", return_value=False
        ),
        mock.patch.object(
            runner_shared, "hold_attended_if_unattended", return_value=False
        ),
        mock.patch.object(
            runner_shared, "_enforce_dispatch_preflight", return_value="proceed"
        ),
    ):
        rc_disp = agy_runipd.main(
            ["resume", str(dispatch_dir), "--repo", str(tmp_path / "dispatch_case")]
        )
    out_disp = capsys.readouterr().out
    assert rc_disp != 0
    assert seen_dispatch == ["q11111"]
    assert "0 queued items remain" not in out_disp
    assert "To retry failed or blocked items in this run:" in out_disp

    # (d) `resume --retry-incomplete` requeues fail-gate/fail-depend items and emits no no-op notice.
    retry_dir = _write_run_state(
        tmp_path / "retry_case",
        [
            _item("aaa111", "executed", position=1),
            _item("bbb222", "fail-gate", position=2),
            _item("ccc333", "fail-depend", position=3),
        ],
        run_id="run-retry-case",
        host="oc",
    )
    retried_ids: list[str] = []

    def succeed_on_retry(
        rd: Path, st: dict[str, Any], it: dict[str, Any], **kw: Any
    ) -> None:
        retried_ids.append(str(it["id6"]))
        it["status"] = "executed"
        oc_runipd.save_state(rd, st)

    with (
        mock.patch.object(oc_runipd, "install_stop_triggers"),
        mock.patch.object(oc_runipd, "execute_item", side_effect=succeed_on_retry),
        mock.patch.object(
            runner_shared, "skip_dispatch_if_already_landed", return_value=False
        ),
        mock.patch.object(
            runner_shared, "refuse_undispatchable_typed_entry", return_value=False
        ),
        mock.patch.object(
            runner_shared, "hold_attended_if_unattended", return_value=False
        ),
        mock.patch.object(
            runner_shared, "_enforce_dispatch_preflight", return_value="proceed"
        ),
    ):
        rc_retry = oc_runipd.main(
            [
                "resume",
                str(retry_dir),
                "--repo",
                str(tmp_path / "retry_case"),
                "--retry-incomplete",
            ]
        )
    out_retry = capsys.readouterr().out
    assert rc_retry == 0
    assert retried_ids == ["bbb222", "ccc333"]
    assert "0 queued items remain" not in out_retry
    assert "aw runs run-retry-case" in out_retry

    # (e) Bare `resume` stays silent when a deferred integration progresses to `executed`.
    deferred_dir = _write_run_state(
        tmp_path / "deferred_case",
        [
            _item("def111", runner_shared.INTEGRATION_DEFERRED_STATUS, position=1),
            _item("bbb222", "fail-gate", position=2),
        ],
        run_id="run-deferred-case",
        host="agy",
    )

    def complete_deferred(
        rd: Path, st: dict[str, Any], *, poll: bool = False, ask: bool = False
    ) -> None:
        for it in st["queue"]:
            if it["id6"] == "def111":
                it["status"] = "executed"

    with (
        mock.patch.object(agy_runipd, "install_stop_triggers"),
        mock.patch.object(
            agy_runipd, "retry_deferred_integrations", side_effect=complete_deferred
        ),
    ):
        rc_def = agy_runipd.main(
            ["resume", str(deferred_dir), "--repo", str(tmp_path / "deferred_case")]
        )
    out_def = capsys.readouterr().out
    assert rc_def != 0
    assert "0 queued items remain" not in out_def
    assert "To retry failed or blocked items in this run:" in out_def

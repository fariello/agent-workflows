"""Behavioral tests for artifact_meta.batch_writes() and batched bulk `aw set`."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from agent_workflows import artifact_meta, cli, plan_readiness
from tests.test_dep_recovery_and_orch_approval_warning import _write_orch
from tests.test_freeze_time_refusal import _init_repo, _write_plan


def test_batch_writes_coalesces_cache_updates_and_flushes_on_exit(
    tmp_path: Path,
) -> None:
    """In-place status updates and disposition moves inside batch_writes() are immediately visible in SQLite on exit."""
    repo = _init_repo(tmp_path / "repo")
    _write_plan(
        repo, "aaa111", status="reviewed", readiness="go-pending-approval", order=1
    )
    _write_plan(
        repo, "bbb222", status="reviewed", readiness="go-pending-approval", order=2
    )
    _write_plan(
        repo, "ccc333", status="reviewed", readiness="go-pending-approval", order=3
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add plans"], cwd=repo, check=True)

    ctx = artifact_meta.legacy_context(repo)

    # Prime index.db and keep scan_once() open across the batch, mirroring `aw set`.
    with artifact_meta.scan_once():
        assert artifact_meta.read("aaa111", project_context=ctx).status == "reviewed"
        assert artifact_meta.read("bbb222", project_context=ctx).status == "reviewed"
        ccc_before = artifact_meta.read("ccc333", project_context=ctx)
        assert ccc_before.status == "reviewed"
        moved_path = ccc_before.path.replace("plans/pending/", "plans/superseded/")

        with artifact_meta.batch_writes():
            r1 = artifact_meta.append(
                "aaa111",
                [
                    {"op": "transition", "from": "reviewed", "to": "approved"},
                    {"op": "set", "fields": {"approval": "2026-12-04, human: ok"}},
                ],
                project_context=ctx,
            )
            r2 = artifact_meta.append(
                "bbb222",
                [
                    {"op": "transition", "from": "reviewed", "to": "approved"},
                    {"op": "set", "fields": {"approval": "2026-12-04, human: ok"}},
                ],
                project_context=ctx,
            )
            r3 = artifact_meta.append(
                "ccc333",
                [
                    {
                        "op": "transition",
                        "from": "reviewed",
                        "to": "superseded",
                        "path": moved_path,
                    }
                ],
                project_context=ctx,
            )
            assert r1["committed"] is True
            assert r2["committed"] is True
            assert r3["committed"] is True

        # Still inside scan_once() (no directory rescan): all 3 updates must be visible in SQLite.
        assert artifact_meta.read("aaa111", project_context=ctx).status == "approved"
        assert artifact_meta.read("bbb222", project_context=ctx).status == "approved"
        ccc_after = artifact_meta.read("ccc333", project_context=ctx)
        assert ccc_after.status == "superseded"
        assert ccc_after.path == moved_path
        assert (repo / ".aw" / "records" / moved_path).is_file()


def test_batch_writes_partial_failure_flushes_committed_records(
    tmp_path: Path,
) -> None:
    """Records already committed to disk before an exception in batch_writes() are still flushed to SQLite."""
    repo = _init_repo(tmp_path / "repo")
    _write_plan(
        repo, "aaa111", status="reviewed", readiness="go-pending-approval", order=1
    )
    _write_plan(
        repo, "bbb222", status="reviewed", readiness="go-pending-approval", order=2
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add plans"], cwd=repo, check=True)

    ctx = artifact_meta.legacy_context(repo)

    with artifact_meta.scan_once():
        assert artifact_meta.read("aaa111", project_context=ctx).status == "reviewed"

        with pytest.raises(RuntimeError, match="mid-batch boom"):
            with artifact_meta.batch_writes():
                res = artifact_meta.append(
                    "aaa111",
                    [
                        {"op": "transition", "from": "reviewed", "to": "approved"},
                        {"op": "set", "fields": {"approval": "2026-12-04, human: ok"}},
                    ],
                    project_context=ctx,
                )
                assert res["committed"] is True
                raise RuntimeError("mid-batch boom")

        # Committed first record was flushed despite the exception; untouched second stayed reviewed.
        assert artifact_meta.read("aaa111", project_context=ctx).status == "approved"
        assert artifact_meta.read("bbb222", project_context=ctx).status == "reviewed"


def test_batch_writes_nested_and_explicit_flush(tmp_path: Path) -> None:
    """Nested batch_writes() is re-entrant and flush_batch_writes() makes mid-batch updates readable."""
    repo = _init_repo(tmp_path / "repo")
    _write_plan(
        repo, "aaa111", status="reviewed", readiness="go-pending-approval", order=1
    )
    _write_plan(
        repo, "bbb222", status="reviewed", readiness="go-pending-approval", order=2
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add plans"], cwd=repo, check=True)

    ctx = artifact_meta.legacy_context(repo)

    with artifact_meta.scan_once():
        assert artifact_meta.read("aaa111", project_context=ctx).status == "reviewed"
        with artifact_meta.batch_writes():
            with artifact_meta.batch_writes():
                artifact_meta.append(
                    "aaa111",
                    [
                        {"op": "transition", "from": "reviewed", "to": "approved"},
                        {"op": "set", "fields": {"approval": "2026-12-04, human: ok"}},
                    ],
                    project_context=ctx,
                )
            artifact_meta.flush_batch_writes()
            assert (
                artifact_meta.read("aaa111", project_context=ctx).status == "approved"
            )
            artifact_meta.append(
                "bbb222",
                [
                    {"op": "transition", "from": "reviewed", "to": "approved"},
                    {"op": "set", "fields": {"approval": "2026-12-04, human: ok"}},
                ],
                project_context=ctx,
            )
        assert artifact_meta.read("bbb222", project_context=ctx).status == "approved"


def test_bulk_set_approved_batches_staleness_and_warns_only_for_unapproved_orchestrator(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Bulk `aw set approved` updates all records, batches staleness lookup, and warns only on orchestrators with unapproved children."""
    repo = _init_repo(tmp_path / "repo")
    child_a = _write_plan(
        repo,
        "aaa001",
        status="reviewed",
        readiness="go-pending-approval",
        setid="seta",
        order=1,
    )
    _write_orch(repo, "aaa000", "seta", "aaa001", child_a)

    child_b = _write_plan(
        repo,
        "bbb001",
        status="reviewed",
        readiness="go-pending-approval",
        setid="setb",
        order=1,
    )
    _write_orch(repo, "bbb000", "setb", "bbb001", child_b)

    _write_plan(
        repo,
        "ccc001",
        status="reviewed",
        readiness="go-pending-approval",
        setid="setc",
        order=1,
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add sets"], cwd=repo, check=True)

    staleness_calls: list[int] = []
    orig_staleness = plan_readiness.review_staleness_index

    def _counting_staleness(repo_root, plan_paths):
        staleness_calls.append(len(list(plan_paths)))
        return orig_staleness(repo_root, plan_paths)

    monkeypatch.setattr(plan_readiness, "review_staleness_index", _counting_staleness)

    rc = cli.main(
        [
            "set",
            "approved",
            "aaa000",
            "aaa001",
            "bbb000",
            "ccc001",
            "-y",
            "--no-commit",
            "--dir",
            str(repo),
        ]
    )
    captured = capsys.readouterr()
    assert rc == 0

    # All 4 requested plans are approved in SQLite immediately; bbb001 stayed reviewed.
    ctx = artifact_meta.legacy_context(repo)
    for pid in ("aaa000", "aaa001", "bbb000", "ccc001"):
        assert artifact_meta.read(pid, project_context=ctx).status == "approved"
    assert artifact_meta.read("bbb001", project_context=ctx).status == "reviewed"

    # Only bbb000 (whose child bbb001 was not approved) triggers the advisory warning.
    assert "warning: orchestrator bbb000" in captured.err
    assert "bbb001 (reviewed)" in captured.err
    assert "orchestrator aaa000" not in captured.err
    assert "ccc001" not in captured.err

    # Pre-computation batches all 4 candidate plans into one staleness lookup (any ipd_lint
    # calls inside orchestrator readiness are served from cache or at most for the 2 orchestrators).
    assert staleness_calls and staleness_calls[0] == 4

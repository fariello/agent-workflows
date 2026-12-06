"""Status setter write-path refusal and cache-independence pins (spec 45xew-rij49 AC-1a, plan 24nef-poc55).

Post-cutover, metadata lives in `.aw/records/meta/<id6>.jsonl` with a two-key in-file mirror
(spec 45xew-rij49 Sections 4.1-4.3 and 7). Phase-B inline-bullet placement byte-pin tests
(`test_w04_*`, `test_w14_*`, `test_w05_*`, `test_w16_*`, `test_w18_*`) were retired at cutover.
Remaining pins verify refusal byte-preservation and mirror + log byte parity across cache states.
"""

from __future__ import annotations

import contextlib
import datetime as _dt
import io
import os
import subprocess
from pathlib import Path

import pytest

from agent_workflows import artifact_core, artifact_meta, cli
from tests.record_builder import RecordBuilder, assert_field

pytestmark = pytest.mark.core

DAY = "2030-01-02"
_FIXED_NOW = _dt.datetime(2030, 1, 2, 0, 0, 0, tzinfo=_dt.timezone.utc)


class _FixedDatetime(_dt.datetime):
    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return _FIXED_NOW.replace(tzinfo=None)
        return _FIXED_NOW.astimezone(tz)


class _FixedDatetimeModule:
    datetime = _FixedDatetime
    timezone = _dt.timezone
    date = _dt.date
    timedelta = _dt.timedelta


@pytest.fixture()
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(artifact_core, "utc_history_date", lambda *a, **k: DAY)
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "pin@example.invalid"], cwd=root)
    subprocess.run(["git", "config", "user.name", "Pinner"], cwd=root)
    for sub in (
        "plans/pending",
        "specs/draft",
        "backlog/open",
        "backlog/blocked",
        "prompts/pending",
        "research",
    ):
        (root / ".aw" / "records" / sub).mkdir(parents=True)
    return root


def _run(root: Path, argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli.main(argv + ["--dir", str(root)])
    return rc, buf.getvalue()


def test_w09_from_spec_unknown_id_refuses_and_leaves_bytes(repo: Path) -> None:
    RecordBuilder(repo).spec(
        title="S",
        when="2026-01-01",
        status="draft",
        id6="sp0001",
        set="sp0001",
        order=1,
        slug="x",
        history=["- 2026-01-01 draft (a): c"],
    )
    plan = RecordBuilder(repo).plan(
        title="F",
        when="2026-01-01",
        status="draft",
        set="fs",
        order=1,
        slug="x",
        id6="fs0001",
        history=["- 2026-01-01 draft (a): c"],
    )
    assert isinstance(plan, Path)
    log_path = repo / ".aw" / "records" / "meta" / "fs0001.jsonl"
    before = plan.read_bytes()
    before_log = log_path.read_bytes()
    rc, out = _run(
        repo,
        [
            "ipd",
            "set",
            "to-review",
            "fs0001",
            "--from-spec",
            "zzzzzz",
            "--yes",
            "--no-commit",
        ],
    )
    assert rc != 0
    assert "zzzzzz" in out
    assert plan.read_bytes() == before
    assert log_path.read_bytes() == before_log


# --------------------------------------------------------------------------------------------------
# E-14: the same setter call gives the same bytes and stdout whatever state the cache is in (AC-1a).
# --------------------------------------------------------------------------------------------------


def _cache_fixture(base: Path, name: str) -> tuple[Path, Path]:
    root = base / name
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    plan = RecordBuilder(root).plan(
        title="C",
        when="2026-01-01",
        status="reviewed",
        readiness="go-pending-approval",
        work_kind="chore",
        priority="low",
        set="cch",
        order=1,
        slug="c",
        id6="cc0001",
        history=["- 2026-01-01 reviewed (a): c"],
        body="## Goal\nG",
    )
    assert isinstance(plan, Path)
    return root, plan


def _prime_cache(root: Path) -> Path:
    ctx = artifact_meta.legacy_context(root)
    artifact_meta.query(project_context=ctx)
    db = Path(ctx.logical_roots["state"]) / "index.db"
    assert db.is_file()
    return db


@pytest.mark.parametrize("cache_state", ["cold", "warm", "deleted", "corrupt"])
def test_cache_state_does_not_change_setter_bytes_or_stdout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cache_state: str
) -> None:
    monkeypatch.setattr(artifact_core, "utc_history_date", lambda *a, **k: DAY)
    monkeypatch.setattr(artifact_meta, "datetime", _FixedDatetimeModule)
    reference, ref_plan = _cache_fixture(tmp_path, "reference")
    rc_ref, out_ref = _run(
        reference, ["set", "approved", "cc0001", "--yes", "--no-commit"]
    )
    ref_bytes = ref_plan.read_bytes()
    ref_log_bytes = (
        reference / ".aw" / "records" / "meta" / "cc0001.jsonl"
    ).read_bytes()

    root, got_path = _cache_fixture(tmp_path, cache_state)
    if cache_state != "cold":
        db = _prime_cache(root)
        if cache_state == "deleted":
            db.unlink()
        elif cache_state == "corrupt":
            db.write_bytes(os.urandom(4096))
    rc, out = _run(root, ["set", "approved", "cc0001", "--yes", "--no-commit"])
    got = got_path.read_bytes()
    got_log = (root / ".aw" / "records" / "meta" / "cc0001.jsonl").read_bytes()
    assert rc == rc_ref == 0
    assert out == out_ref
    assert got == ref_bytes
    assert got_log == ref_log_bytes
    assert_field(got_path, "status", "approved")

"""Behavioral core tests for dual-format artifact ID support across spec, backlog, authoring, lifecycle, and plan-index readers.

Covers spec ``76yeh-wib20`` R1, R4.3, R5.1-R5.3, AC-1, and AC-2 across:
- ``agent_workflows.specs`` (``companion_log_path``, ``read_spec_state``, ``run_migrate``, ``run_note``, ``_existing_spec_ids``),
- ``agent_workflows.backlog`` (``companion_log_path``, ``read_item_state``, ``_validate_backlog_fields``, ``run_check``),
- ``agent_workflows.ipd_authoring`` (``_declared_plan_id``, ``insert_id_line``),
- ``agent_workflows.ipd_lifecycle`` (``_resolve_plan_state``, ``begin``, ``is_own_meta_log_path``),
- ``agent_workflows.plans_index`` (``plan_entry``, ``_plan_cite_matcher``, ``check_drift``),
- ``agent_workflows.plans_archive`` (``plan_shard_move``), and
- ``agent_workflows.plans_refs`` (``_read_id``, ``_find_plan_by_id``).
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    artifact_meta,
    backlog,
    ipd_authoring,
    ipd_lifecycle,
    plans_archive,
    plans_index,
    plans_refs,
    specs,
)

pytestmark = pytest.mark.core

ID10_PRIMARY = "43bim-tox82"
ID10_ALT = "10pev-diw99"
ID6_LEGACY = "99mu2h"
ID6_ALT = "64hiw-mat56"

MALFORMED_AC1_IDS = (
    "03bim-tox82",  # leading zero (M must be 1-9)
    "43lim-tox82",  # excluded consonant 'l'
    "43BIM-TOX82",  # uppercase ASCII (non-canonical for stored values)
    "43bimtox82",  # compact without hyphen (non-canonical for stored values)
    "43bim-tox82\n",  # trailing newline
)


def _make_v2_repo(repo_root: Path) -> Any:
    """Create a minimal metadata-v2 repository layout and project context."""
    records_root = repo_root / ".aw" / "records"
    state_root = repo_root / ".aw" / "state"
    config_root = repo_root / ".aw" / "config"
    records_root.mkdir(parents=True, exist_ok=True)
    state_root.mkdir(parents=True, exist_ok=True)
    config_root.mkdir(parents=True, exist_ok=True)
    (config_root / "project.json").write_text(
        json.dumps({"metadata_schema": 2}), encoding="utf-8"
    )
    return type(
        "Ctx",
        (),
        {
            "logical_roots": {
                "records": str(records_root),
                "state": str(state_root),
            },
            "repo_root": repo_root,
        },
    )()


def _init_git_repo(repo_root: Path) -> None:
    """Initialize a minimal git repository with one commit in ``repo_root``."""
    subprocess.run(
        ["git", "init", "-b", "main"],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "tester@example.com"],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Tester"],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "add", "."],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "commit", "-m", "init"],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    )


def _make_backlog_item(
    *,
    item_id: str,
    status: str = "open",
    set_id: str = "artifact-ids",
    priority: str = "medium",
    kind: str = "feature",
    summary: str = "Sample backlog item",
) -> backlog.BacklogItem:
    """Build a populated BacklogItem instance."""
    item = backlog.BacklogItem()
    item.id = item_id
    item.status = status
    item.set = set_id
    item.priority = priority
    item.kind = kind
    item.summary = summary
    return item


def _write_v2_record(
    ctx: Any,
    *,
    artifact_id: str,
    record_type: str,
    rel_under_records: str,
    status: str,
    set_id: str = "artifact-ids",
    order: int | None = 1,
    title: str = "Sample record",
    extra_fields: dict[str, Any] | None = None,
    body: str = "\n# Sample\n\nBody text.\n",
) -> Path:
    """Create one metadata-v2 record and its companion meta/<id>.jsonl log."""
    records_root = Path(ctx.logical_roots["records"])
    dest = records_root / rel_under_records
    dest.parent.mkdir(parents=True, exist_ok=True)
    fields: dict[str, Any] = {
        "status": status,
        "set": set_id,
        "title": title,
        "short_description": "Sample description",
        "filename_date": "20261204",
        "created_day": "2026-12-04",
        "last_history_day": "2026-12-04",
    }
    if order is not None and record_type != "backlog":
        fields["order"] = order
    if extra_fields:
        fields.update(extra_fields)
    res = artifact_meta.create(
        artifact_id,
        record_type,
        fields,
        body,
        destination=dest,
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res.get("committed"), f"artifact_meta.create failed: {res}"
    return dest


# --------------------------------------------------------------------------------------
# specs.py
# --------------------------------------------------------------------------------------


class TestSpecsReaders:
    """Verify specs.py read, note, migrate, and existing-ID helpers accept both ID formats."""

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_companion_log_and_read_spec_state_accept_canonical_ids(
        self, tmp_path: Path, artifact_id: str
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        spec_path = _write_v2_record(
            ctx,
            artifact_id=artifact_id,
            record_type="spec",
            rel_under_records=f"specs/20261204-artifact-ids-01-{artifact_id}-sample.spec.md",
            status="approved",
            title="Dual-format spec",
            body="\n# Spec: Dual-format spec\n\n## Scope\n\nTest scope.\n",
        )
        text = spec_path.read_text(encoding="utf-8")

        log_path = specs.companion_log_path(spec_path, text, repo_root=tmp_path)
        assert (
            log_path == tmp_path / ".aw" / "records" / "meta" / f"{artifact_id}.jsonl"
        )
        assert log_path.is_file()

        state, has_history, log_error = specs.read_spec_state(
            spec_path, text, repo_root=tmp_path
        )
        assert log_error is None
        assert has_history is True
        assert state is not None
        assert state.id6 == artifact_id
        assert state.status == "approved"

    @pytest.mark.parametrize("bad_id", MALFORMED_AC1_IDS)
    def test_companion_log_and_read_spec_state_reject_malformed_ids(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad_id: str
    ) -> None:
        _make_v2_repo(tmp_path)
        spec_path = (
            tmp_path
            / ".aw"
            / "records"
            / "specs"
            / "20261204-artifact-ids-01-bad-sample.spec.md"
        )
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        # Quote newline-bearing values so the YAML value itself carries the newline, not a blank line.
        yaml_id = json.dumps(bad_id) if "\n" in bad_id else bad_id
        text = f"---\nid: {yaml_id}\nstatus: draft\n---\n# Spec: Bad ID\n"
        spec_path.write_text(text, encoding="utf-8")

        assert specs.companion_log_path(spec_path, text, repo_root=tmp_path) is None
        assert specs.read_spec_state(spec_path, text, repo_root=tmp_path) == (
            None,
            None,
            None,
        )

        # Also exercise specs.py's own is_valid_artifact_id guard directly on every malformed string.
        monkeypatch.setattr(artifact_meta, "read_mirror_id6", lambda _t: bad_id)
        assert specs.companion_log_path(spec_path, text, repo_root=tmp_path) is None
        assert specs.read_spec_state(spec_path, text, repo_root=tmp_path) == (
            None,
            None,
            None,
        )

    def test_existing_spec_ids_collects_both_formats_and_skips_malformed(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        _write_v2_record(
            ctx,
            artifact_id=ID10_PRIMARY,
            record_type="spec",
            rel_under_records=f"specs/20261204-artifact-ids-01-{ID10_PRIMARY}-id10.spec.md",
            status="draft",
            title="ID10 spec",
        )
        _write_v2_record(
            ctx,
            artifact_id=ID6_LEGACY,
            record_type="spec",
            rel_under_records=f"specs/20261204-artifact-ids-02-{ID6_LEGACY}-id6.spec.md",
            status="draft",
            title="ID6 spec",
        )
        bad_spec = (
            tmp_path
            / ".aw"
            / "records"
            / "specs"
            / "20261204-artifact-ids-03-43BIM-TOX82-bad.spec.md"
        )
        bad_spec.write_text(
            "# Spec: Bad\n\n- Id: 43BIM-TOX82\n- Status: draft\n", encoding="utf-8"
        )

        found = specs._existing_spec_ids(tmp_path)
        assert ID10_PRIMARY in found
        assert ID6_LEGACY in found
        assert "43BIM-TOX82" not in found

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_run_note_appends_to_companion_log_for_both_formats(
        self, tmp_path: Path, artifact_id: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        spec_path = _write_v2_record(
            ctx,
            artifact_id=artifact_id,
            record_type="spec",
            rel_under_records=f"specs/20261204-artifact-ids-01-{artifact_id}-note.spec.md",
            status="draft",
            title="Note target",
        )
        args = argparse.Namespace(
            path=str(spec_path),
            message="Recorded dual-format note",
            date="2026-12-04",
        )
        rc = specs.run_note(args)
        assert rc == 0
        out = capsys.readouterr().out
        assert "appended a note event" in out
        events = artifact_meta.history(artifact_id, project_context=ctx)
        assert any(
            ev.get("op") == "note" and ev.get("message") == "Recorded dual-format note"
            for ev in events
        )

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_run_migrate_updates_companion_log_for_both_formats(
        self, tmp_path: Path, artifact_id: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        spec_path = _write_v2_record(
            ctx,
            artifact_id=artifact_id,
            record_type="spec",
            rel_under_records=f"specs/20261204-artifact-ids-01-{artifact_id}-mig.spec.md",
            status="draft",
            title="Migrate target",
        )
        args = argparse.Namespace(
            path=str(spec_path),
            status="to-review",
            gate_kind=None,
            gate_ref=None,
            gate_summary=None,
            canonical=False,
            date="2026-12-04",
        )
        rc = specs.run_migrate(args)
        assert rc == 0
        assert "-> to-review" in capsys.readouterr().out
        st = artifact_meta.read(artifact_id, project_context=ctx)
        assert st.id6 == artifact_id
        assert st.status == "to-review"


# --------------------------------------------------------------------------------------
# backlog.py
# --------------------------------------------------------------------------------------


class TestBacklogReaders:
    """Verify backlog.py read, field validation, and duplicate check accept both ID formats."""

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_companion_log_and_read_item_state_accept_canonical_ids(
        self, tmp_path: Path, artifact_id: str
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        item_path = _write_v2_record(
            ctx,
            artifact_id=artifact_id,
            record_type="backlog",
            rel_under_records=f"backlog/open/20261204-artifact-ids-01-{artifact_id}-item.backlog.md",
            status="open",
            title="Dual-format backlog item",
            extra_fields={
                "priority": "medium",
                "work_kind": "feature",
                "summary": "Dual-format backlog item",
            },
            body="\n# Backlog item: Dual-format backlog item\n\nDetails.\n",
        )
        text = item_path.read_text(encoding="utf-8")

        log_path = backlog.companion_log_path(item_path, text, repo_root=tmp_path)
        assert (
            log_path == tmp_path / ".aw" / "records" / "meta" / f"{artifact_id}.jsonl"
        )
        assert log_path.is_file()

        state, has_history, log_error = backlog.read_item_state(
            item_path, text, repo_root=tmp_path
        )
        assert log_error is None
        assert has_history is True
        assert state is not None
        assert state.id6 == artifact_id
        assert state.status == "open"

    @pytest.mark.parametrize("bad_id", MALFORMED_AC1_IDS)
    def test_companion_log_and_read_item_state_reject_malformed_ids(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad_id: str
    ) -> None:
        _make_v2_repo(tmp_path)
        item_path = (
            tmp_path
            / ".aw"
            / "records"
            / "backlog"
            / "open"
            / "20261204-artifact-ids-01-bad-item.backlog.md"
        )
        item_path.parent.mkdir(parents=True, exist_ok=True)
        yaml_id = json.dumps(bad_id) if "\n" in bad_id else bad_id
        text = f"---\nid: {yaml_id}\nstatus: open\n---\n# Backlog item: Bad\n"
        item_path.write_text(text, encoding="utf-8")

        assert backlog.companion_log_path(item_path, text, repo_root=tmp_path) is None
        _state, has_history, log_error = backlog.read_item_state(
            item_path, text, repo_root=tmp_path
        )
        assert has_history is None
        assert log_error is None

        # Also exercise backlog.py's own is_valid_artifact_id guard directly on every malformed string.
        monkeypatch.setattr(artifact_meta, "read_mirror_id6", lambda _t: bad_id)
        assert backlog.companion_log_path(item_path, text, repo_root=tmp_path) is None
        _state2, has_history2, log_error2 = backlog.read_item_state(
            item_path, text, repo_root=tmp_path
        )
        assert has_history2 is None
        assert log_error2 is None

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_validate_backlog_fields_accepts_both_canonical_formats(
        self, tmp_path: Path, artifact_id: str
    ) -> None:
        item_path = (
            tmp_path
            / ".aw"
            / "records"
            / "backlog"
            / "open"
            / f"20261204-artifact-ids-01-{artifact_id}-ok.backlog.md"
        )
        item = _make_backlog_item(
            item_id=artifact_id,
            summary="Valid backlog item",
        )
        drift = backlog._validate_backlog_fields(
            f".aw/records/backlog/open/{item_path.name}", item_path, item, None
        )
        assert not any(d.rule == "backlog.id-invalid" for d in drift)

    @pytest.mark.parametrize("bad_id", MALFORMED_AC1_IDS)
    def test_validate_backlog_fields_flags_malformed_ids_with_updated_wording(
        self, tmp_path: Path, bad_id: str
    ) -> None:
        item_path = (
            tmp_path
            / ".aw"
            / "records"
            / "backlog"
            / "open"
            / "20261204-artifact-ids-01-bad-item.backlog.md"
        )
        item = _make_backlog_item(
            item_id=bad_id,
            summary="Invalid backlog item",
        )
        drift = backlog._validate_backlog_fields(
            f".aw/records/backlog/open/{item_path.name}", item_path, item, None
        )
        id_errors = [d for d in drift if d.rule == "backlog.id-invalid"]
        assert len(id_errors) == 1
        assert "missing/invalid artifact id" in id_errors[0].detail

    def test_run_check_detects_duplicate_id10_and_passes_mixed_unique(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        _write_v2_record(
            ctx,
            artifact_id=ID10_PRIMARY,
            record_type="backlog",
            rel_under_records=f"backlog/open/20261204-artifact-ids-01-{ID10_PRIMARY}-first.backlog.md",
            status="open",
            title="First item",
            extra_fields={
                "priority": "medium",
                "work_kind": "feature",
                "summary": "First item",
            },
            body="\n# Backlog item: First item\n",
        )
        _write_v2_record(
            ctx,
            artifact_id=ID6_LEGACY,
            record_type="backlog",
            rel_under_records=f"backlog/open/20261204-artifact-ids-02-{ID6_LEGACY}-second.backlog.md",
            status="open",
            title="Second item",
            extra_fields={
                "priority": "medium",
                "work_kind": "feature",
                "summary": "Second item",
            },
            body="\n# Backlog item: Second item\n",
        )
        args = argparse.Namespace(
            dir=str(tmp_path), agent=False, json=True, quiet=False
        )
        rc = backlog.run_check(args)
        out = json.loads(capsys.readouterr().out)
        assert rc == 0, f"expected clean check, got {out}"

        # Add a second file referencing the same id10 to prove run_check tracks id10 in seen_ids.
        dup_path = (
            tmp_path
            / ".aw"
            / "records"
            / "backlog"
            / "open"
            / f"20261204-artifact-ids-03-{ID10_PRIMARY}-dup.backlog.md"
        )
        dup_path.write_text(
            f"---\nid: {ID10_PRIMARY}\nstatus: open\n---\n# Backlog item: Dup\n",
            encoding="utf-8",
        )
        rc_dup = backlog.run_check(args)
        out_dup = json.loads(capsys.readouterr().out)
        assert rc_dup == 1
        rules = [d["rule"] for d in out_dup["diagnostics"]]
        assert "backlog.id-duplicate" in rules


# --------------------------------------------------------------------------------------
# ipd_authoring.py
# --------------------------------------------------------------------------------------


class TestIpdAuthoringReaders:
    """Verify ipd_authoring._declared_plan_id and insert_id_line guard both canonical formats."""

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_declared_plan_id_and_insert_id_line_guard_canonical_ids(
        self, artifact_id: str
    ) -> None:
        bullet_plan = (
            "# IPD: Sample plan\n\n"
            "- Author: tester\n"
            f"- Id: {artifact_id}\n"
            "- Status: pending\n\n"
            "## Concern\n\nDetails.\n"
        )
        assert ipd_authoring._declared_plan_id(bullet_plan) == artifact_id
        assert ipd_authoring.insert_id_line(bullet_plan, ID6_ALT) is None

        mirror_plan = (
            f"---\nid: {artifact_id}\nstatus: approved\n---\n"
            "# IPD: Sample mirror plan\n\n"
            "- Author: tester\n\n"
            "## Concern\n\nDetails.\n"
        )
        assert ipd_authoring._declared_plan_id(mirror_plan) == artifact_id
        assert ipd_authoring.insert_id_line(mirror_plan, ID6_ALT) is None

    @pytest.mark.parametrize(
        "bad_id",
        ["03bim-tox82", "43lim-tox82", "43BIM-TOX82", "43bimtox82"],
    )
    def test_declared_plan_id_rejects_malformed_ids(self, bad_id: str) -> None:
        plan_text = (
            "# IPD: Bad ID plan\n\n"
            "- Author: tester\n"
            f"- Id: {bad_id}\n"
            "- Status: pending\n\n"
            "## Concern\n\nDetails.\n"
        )
        assert ipd_authoring._declared_plan_id(plan_text) is None


# --------------------------------------------------------------------------------------
# ipd_lifecycle.py
# --------------------------------------------------------------------------------------


class TestIpdLifecycleReaders:
    """Verify ipd_lifecycle._resolve_plan_state, begin, and is_own_meta_log_path."""

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_resolve_plan_state_loads_companion_log(
        self, tmp_path: Path, artifact_id: str
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        plan_path = _write_v2_record(
            ctx,
            artifact_id=artifact_id,
            record_type="ipd",
            rel_under_records=f"plans/pending/20261204-artifact-ids-01-{artifact_id}-sample.ipd.md",
            status="approved",
            title="Lifecycle plan",
            extra_fields={"plan_role": "child", "priority": "medium"},
            body="\n# IPD: Lifecycle plan\n\n## Concern\n\nDetails.\n",
        )
        text = plan_path.read_text(encoding="utf-8")

        st = ipd_lifecycle._resolve_plan_state(plan_path, text, repo_root=tmp_path)
        assert st is not None
        assert st.id6 == artifact_id
        assert st.status == "approved"

    @pytest.mark.parametrize("bad_id", MALFORMED_AC1_IDS)
    def test_resolve_plan_state_rejects_malformed_ids(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad_id: str
    ) -> None:
        _make_v2_repo(tmp_path)
        plan_path = (
            tmp_path
            / ".aw"
            / "records"
            / "plans"
            / "pending"
            / "20261204-artifact-ids-01-bad-sample.ipd.md"
        )
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        yaml_id = json.dumps(bad_id) if "\n" in bad_id else bad_id
        text = f"---\nid: {yaml_id}\nstatus: approved\n---\n# IPD: Bad\n"
        plan_path.write_text(text, encoding="utf-8")

        assert (
            ipd_lifecycle._resolve_plan_state(plan_path, text, repo_root=tmp_path)
            is None
        )
        monkeypatch.setattr(artifact_meta, "read_mirror_id6", lambda _t: bad_id)
        assert (
            ipd_lifecycle._resolve_plan_state(plan_path, text, repo_root=tmp_path)
            is None
        )

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_begin_accepts_canonical_ids_past_id_validation(
        self, tmp_path: Path, artifact_id: str
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        plan_path = _write_v2_record(
            ctx,
            artifact_id=artifact_id,
            record_type="ipd",
            rel_under_records=f"plans/pending/20261204-artifact-ids-01-{artifact_id}-begin.ipd.md",
            status="approved",
            title="Begin test plan",
            extra_fields={"plan_role": "child", "priority": "medium"},
            body="\n# IPD: Begin test plan\n\n## Concern\n\nMinimal body.\n",
        )
        _init_git_repo(tmp_path)

        res = ipd_lifecycle.begin(
            tmp_path,
            plan_path,
            actor="antigravity/gemini",
            timestamp="2026-12-04T00:00:00Z",
            env={},
        )
        # May refuse later at pre-execution lint on this minimal body, but must NOT fail the Id check.
        assert "cannot bind a receipt" not in res.message
        assert "has no valid artifact Id" not in res.message

    def test_begin_refuses_uppercase_malformed_id_with_updated_wording(
        self, tmp_path: Path
    ) -> None:
        _make_v2_repo(tmp_path)
        plan_path = (
            tmp_path
            / ".aw"
            / "records"
            / "plans"
            / "pending"
            / "20261204-artifact-ids-01-bad-begin.ipd.md"
        )
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan_path.write_text(
            "# IPD: Bad ID begin\n\n- Id: 43BIM-TOX82\n- Status: approved\n\n## Concern\n\nBad.\n",
            encoding="utf-8",
        )
        _init_git_repo(tmp_path)

        res = ipd_lifecycle.begin(
            tmp_path,
            plan_path,
            actor="antigravity/gemini",
            timestamp="2026-12-04T00:00:00Z",
            env={},
        )
        assert res.exit_code == ipd_lifecycle.EXIT_CANNOT_RUN
        assert "has no valid artifact Id" in res.message
        assert "6-char" not in res.message

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_is_own_meta_log_path_handles_both_formats_and_rejects_other_or_malformed(
        self, artifact_id: str
    ) -> None:
        plan_rel = f".aw/records/plans/pending/20261204-artifact-ids-01-{artifact_id}-own.ipd.md"
        own_log = f".aw/records/meta/{artifact_id}.jsonl"
        other_log = f".aw/records/meta/{ID10_ALT}.jsonl"

        assert (
            ipd_lifecycle.is_own_meta_log_path(own_log, plan_rel, plan_id=artifact_id)
            is True
        )
        # Also verify filename-derived ID when plan_id is omitted.
        assert ipd_lifecycle.is_own_meta_log_path(own_log, plan_rel) is True
        assert (
            ipd_lifecycle.is_own_meta_log_path(other_log, plan_rel, plan_id=artifact_id)
            is False
        )
        assert (
            ipd_lifecycle.is_own_meta_log_path(
                ".aw/records/meta/43BIM-TOX82.jsonl", plan_rel, plan_id="43BIM-TOX82"
            )
            is False
        )


# --------------------------------------------------------------------------------------
# plans_index.py
# --------------------------------------------------------------------------------------


class TestPlansIndexReaders:
    """Verify plans_index.plan_entry, _plan_cite_matcher, and check_drift."""

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_plan_entry_accepts_both_formats_log_backed_and_text_fallback(
        self, tmp_path: Path, artifact_id: str
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        plans_dir = tmp_path / ".aw" / "records" / "plans"
        plan_path = _write_v2_record(
            ctx,
            artifact_id=artifact_id,
            record_type="ipd",
            rel_under_records=f"plans/pending/20261204-artifact-ids-01-{artifact_id}-idx.ipd.md",
            status="approved",
            title="Index plan",
            extra_fields={"plan_role": "child"},
            body="\n# IPD: Index plan\n\n## Concern\n\nBody.\n",
        )

        # Log-backed path (default _states=None).
        res_log = plans_index.plan_entry(plans_dir, plan_path, ignored_dirs=set())
        assert res_log is not None
        entry_log, drift_log = res_log
        assert entry_log.plan_id == artifact_id
        assert not any(d.rule == "id-invalid" for d in drift_log)

        # Text-fallback path (_states={}).
        res_txt = plans_index.plan_entry(
            plans_dir, plan_path, ignored_dirs=set(), _states={}
        )
        assert res_txt is not None
        entry_txt, drift_txt = res_txt
        assert entry_txt.plan_id == artifact_id
        assert not any(d.rule == "id-invalid" for d in drift_txt)

    def test_plan_entry_emits_id_invalid_with_dual_format_message(
        self, tmp_path: Path
    ) -> None:
        plans_dir = tmp_path / ".aw" / "records" / "plans"
        plan_path = plans_dir / "pending" / "20261204-artifact-ids-01-bad-idx.ipd.md"
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan_path.write_text("# IPD: Bad\n\n- Id: 43BIM-TOX82\n", encoding="utf-8")

        fake_state = type(
            "FakeState",
            (),
            {
                "id_derived": False,
                "id6": "43BIM-TOX82",
                "fields": {"plan_role": "child", "set": "artifact-ids", "order": 1},
                "status": "approved",
                "created_day": "2026-12-04",
                "filename_date": "20261204",
            },
        )()
        res = plans_index.plan_entry(
            plans_dir,
            plan_path,
            ignored_dirs=set(),
            _states={plan_path.resolve(): fake_state},
        )
        assert res is not None
        entry, drift = res
        assert entry is not None
        invalid = [d for d in drift if d.rule == "id-invalid"]
        assert len(invalid) == 1
        assert "MNCuVCu-CuVCuMN" in invalid[0].detail
        assert "6-char base36" in invalid[0].detail

        # Text-fallback returns plan_id=None for malformed id.
        res_txt = plans_index.plan_entry(
            plans_dir, plan_path, ignored_dirs=set(), _states={}
        )
        assert res_txt is not None
        entry_txt, drift_txt = res_txt
        assert entry_txt is not None
        assert entry_txt.plan_id is None
        assert any(d.rule == "id-missing" for d in drift_txt)

    def test_plan_cite_matcher_extracts_id10_and_id6_without_prefix_leak(self) -> None:
        assert plans_index._plan_cite_matcher(f"See PLAN-{ID10_PRIMARY}, next.") == [
            ID10_PRIMARY
        ]
        assert plans_index._plan_cite_matcher(f"See PLAN-{ID6_LEGACY} here.") == [
            ID6_LEGACY
        ]
        assert plans_index._plan_cite_matcher(
            f"Both PLAN-{ID10_PRIMARY} and PLAN-{ID6_LEGACY}."
        ) == [ID10_PRIMARY, ID6_LEGACY]
        assert (
            plans_index._plan_cite_matcher(f"Do not match PLAN-{ID10_PRIMARY}0.") == []
        )
        assert plans_index._plan_cite_matcher("Ignore PLAN-43BIM-TOX82.") == []

    def test_check_drift_recognizes_plan_id10_citation_as_live(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        plans_dir = tmp_path / ".aw" / "records" / "plans"
        _write_v2_record(
            ctx,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            rel_under_records=f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-cited.ipd.md",
            status="approved",
            title="Cited plan",
            extra_fields={"plan_role": "child"},
            body="\n# IPD: Cited plan\n\n## Concern\n\nCited.\n",
        )
        doc = tmp_path / "README.md"
        doc.write_text(f"Implemented in PLAN-{ID10_PRIMARY}.\n", encoding="utf-8")
        _init_git_repo(tmp_path)

        drift = plans_index.check_drift(tmp_path, plans_dir)
        dangling = [d for d in drift if d.rule == "dangling-citation"]
        assert dangling == []


# --------------------------------------------------------------------------------------
# plans_archive.py
# --------------------------------------------------------------------------------------


class TestPlansArchiveReaders:
    """Verify plans_archive.plan_shard_move handles id10 and legacy id6 in text fallback."""

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_plan_shard_move_text_fallback_reads_canonical_ids(
        self, tmp_path: Path, artifact_id: str
    ) -> None:
        plans_dir = tmp_path / ".aw" / "records" / "plans"
        plan_path = (
            plans_dir
            / "executed"
            / f"20261204-artifact-ids-01-{artifact_id}-done.ipd.md"
        )
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan_path.write_text(
            f"---\nid: {artifact_id}\nstatus: executed\n---\n"
            "# IPD: Done plan\n\n- Date: 2026-12-04\n",
            encoding="utf-8",
        )

        move = plans_archive.plan_shard_move(plans_dir, plan_path, _states={})
        assert move is not None
        assert move.id6 == artifact_id
        assert move.old_path == plan_path
        assert move.new_path.parent.parent == plans_dir / "executed"

    def test_plan_shard_move_text_fallback_ignores_malformed_id(
        self, tmp_path: Path
    ) -> None:
        plans_dir = tmp_path / ".aw" / "records" / "plans"
        plan_path = plans_dir / "executed" / "20261204-artifact-ids-01-bad-done.ipd.md"
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan_path.write_text(
            "# IPD: Bad done\n\n- Id: 43BIM-TOX82\n- Date: 2026-12-04\n",
            encoding="utf-8",
        )

        move = plans_archive.plan_shard_move(plans_dir, plan_path, _states={})
        assert move is not None
        assert move.id6 is None


# --------------------------------------------------------------------------------------
# plans_refs.py
# --------------------------------------------------------------------------------------


class TestPlansRefsReaders:
    """Verify plans_refs._read_id and _find_plan_by_id support both canonical formats."""

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_read_id_accepts_canonical_and_rejects_malformed(
        self, artifact_id: str
    ) -> None:
        text = f"---\nid: {artifact_id}\nstatus: approved\n---\n# IPD: Ref\n"
        assert plans_refs._read_id(text) == artifact_id

        for bad_id in ("03bim-tox82", "43lim-tox82", "43BIM-TOX82", "43bimtox82"):
            bad_text = f"# IPD: Bad\n\n- Id: {bad_id}\n"
            assert plans_refs._read_id(bad_text) is None

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_find_plan_by_id_finds_canonical_and_rejects_malformed(
        self, tmp_path: Path, artifact_id: str
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        plans_dir = tmp_path / ".aw" / "records" / "plans"
        plan_path = _write_v2_record(
            ctx,
            artifact_id=artifact_id,
            record_type="ipd",
            rel_under_records=f"plans/pending/20261204-artifact-ids-01-{artifact_id}-ref.ipd.md",
            status="approved",
            title="Ref lookup plan",
            extra_fields={"plan_role": "child"},
            body="\n# IPD: Ref lookup plan\n\n## Concern\n\nLookup.\n",
        )

        found = plans_refs._find_plan_by_id(plans_dir, artifact_id)
        assert found == plan_path.resolve()

        for bad_id in MALFORMED_AC1_IDS:
            assert plans_refs._find_plan_by_id(plans_dir, bad_id) is None

    def test_find_plan_by_id_text_fallback_dir_finds_id10(self, tmp_path: Path) -> None:
        custom_dir = tmp_path / "custom_plan_tree"
        _make_v2_repo(custom_dir)
        plan_path = (
            custom_dir
            / "pending"
            / f"20261204-artifact-ids-01-{ID10_PRIMARY}-fallback.ipd.md"
        )
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan_path.write_text(
            f"# IPD: Fallback\n\n- Id: {ID10_PRIMARY}\n- Status: approved\n",
            encoding="utf-8",
        )

        assert plans_refs._find_plan_by_id(custom_dir, ID10_PRIMARY) == plan_path
        assert plans_refs._find_plan_by_id(custom_dir, "43BIM-TOX82") is None

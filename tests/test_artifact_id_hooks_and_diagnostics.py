"""Behavioral core tests for dual-format artifact ID support across rename/CLI readers, pre-commit hooks, doctor, and production checks.

Covers spec ``76yeh-wib20`` R1, R4.1, R4.3, R5.1-R5.3, AC-1, and AC-2 across:
- ``agent_workflows.artifact_rename`` (``_bullet_id6``, ``_read_existing_id6``, ``_existing_type_id6s``),
- ``agent_workflows.cli`` (``aw find`` positional/``--id``/collision/prompt readers, ``aw describe``, ``_artifact_core_id6``),
- ``agent_workflows.hooks.executed_transition_gate`` (``_plan_id_of``, ``check``),
- ``agent_workflows.hooks.meta_log_append_gate`` (``staged_log_messages`` including path-traversal/casing refusals),
- ``agent_workflows.hooks.ipd_dependency_statement_gate`` (``_staged_ipd_overlay``, ``check``),
- ``agent_workflows.doctor`` (``_extract_record_id6``, ``build_remediation``), and
- ``agent_workflows.production_checks`` (``_plan_id_from_state``, ``_read_staged_state``, ``_read_plan_state``,
  ``_find_spec_state_and_path``, ``_find_backlog_state_and_path``, ``backlog_graduate_legitimacy``).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from agent_workflows import (
    artifact_core,
    artifact_meta,
    artifact_rename,
    check_engine,
    cli,
    doctor,
    ipd_schema,
    meta_cli,
    production_checks,
)
from agent_workflows.hooks import (
    executed_transition_gate,
    ipd_dependency_statement_gate,
    meta_log_append_gate,
)


ID10_PRIMARY = "43bim-tox82"
ID10_PRIMARY_COMPACT = "43BIMTOX82"
ID10_ALT = "10pev-diw99"
ID10_ALT_COMPACT = "10PEVDIW99"
ID10_SPEC = "22kaf-pod34"
ID10_SPEC_COMPACT = "22KAFPOD34"
ID10_BACKLOG = "44mib-zen56"
ID10_RESEARCH = "55nad-wup71"
ID10_RESEARCH_COMPACT = "55NADWUP71"
ID10_PROMPT = "66pob-yem83"

ID6_LEGACY = "99mu2h"
ID6_ALT = "ab12cd"
ID6_SPEC = "c3d4e5"
ID6_BACKLOG = "bkl001"
ID6_PLAN = "pln001"


def _git(repo_root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.stdout


def _init_git_repo(repo_root: Path) -> None:
    _git(repo_root, "init", "-q", "-b", "main")
    _git(repo_root, "config", "user.email", "tester@example.invalid")
    _git(repo_root, "config", "user.name", "Test Agent")
    _git(repo_root, "config", "commit.gpgsign", "false")
    (repo_root / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    _git(repo_root, "add", ".gitignore")
    _git(repo_root, "commit", "-q", "-m", "init")


def _make_v2_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str = "repo",
    with_git: bool = False,
    extra_config: dict[str, Any] | None = None,
) -> Path:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    repo = (tmp_path / name).resolve()
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "state").mkdir(parents=True, exist_ok=True)
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {"metadata_schema": 2}
    if extra_config:
        payload.update(extra_config)
    (cfg / "project.json").write_text(json.dumps(payload) + "\n", encoding="utf-8")
    if with_git:
        _init_git_repo(repo)
    return repo


def _create_record(
    repo: Path,
    *,
    artifact_id: str,
    record_type: str,
    dest_rel: str,
    fields: dict[str, Any],
    body: str = "# Sample\n\nBody text.\n",
) -> Path:
    ctx = meta_cli.meta_context(repo)
    dest = ctx.records_root / dest_rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    res = artifact_meta.create(
        artifact_id,
        record_type,
        fields,
        body,
        destination=dest_rel,
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res.get("committed"), f"create failed for {artifact_id}: {res}"
    return dest


def _plan_body(title: str = "Sample plan") -> str:
    return (
        f"# IPD: {title}\n\n"
        "## Concern\n\nTest concern.\n\n"
        "## Scope\n\nTest scope.\n\n"
        "## Goal\n\nTest goal.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 Do thing\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Validation and cross-check\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: paste output\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n"
    )


def _write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _create_log_event(artifact_id: str, *, status: str = "draft") -> dict[str, Any]:
    return {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-04T12:00:00Z",
        "actor": {"tool": "aw ipd scaffold"},
        "op": "create",
        "path": f"plans/pending/20261204-demo-01-{artifact_id}-sample.ipd.md",
        "fields": {
            "id": artifact_id,
            "type": "ipd",
            "status": status,
            "set": "demo",
            "order": 1,
            "plan_role": "child",
            "scope_paths": ["sample.py"],
            "item_dependencies": "none",
        },
    }


def _note_event(seq: int = 2, append: int = 2, msg: str = "note") -> dict[str, Any]:
    return {
        "v": 1,
        "seq": seq,
        "append": append,
        "at": "2026-12-04T12:01:00Z",
        "actor": {"tool": "aw ipd note"},
        "op": "note",
        "message": msg,
    }


# --------------------------------------------------------------------------------------
# 1. artifact_rename read helpers
# --------------------------------------------------------------------------------------


@pytest.mark.core
class TestArtifactRenameReaders:
    """Dual-format strict validation for artifact_rename read helpers."""

    def test_bullet_id6_accepts_id10_and_id6_rejects_malformed(self) -> None:
        valid_id10 = f"# Plan\n\n- Id: {ID10_PRIMARY}\n- Status: draft\n"
        valid_id6 = f"# Plan\n\n- Id: {ID6_LEGACY}\n- Status: draft\n"
        upper_id10 = "# Plan\n\n- Id: 43BIM-TOX82\n- Status: draft\n"
        compact_id10 = "# Plan\n\n- Id: 43bimtox82\n- Status: draft\n"
        bad_digit_id10 = "# Plan\n\n- Id: 03bim-tox82\n- Status: draft\n"

        assert artifact_rename._bullet_id6(valid_id10) == ID10_PRIMARY
        assert artifact_rename._bullet_id6(valid_id6) == ID6_LEGACY
        assert artifact_rename._bullet_id6(upper_id10) is None
        assert artifact_rename._bullet_id6(compact_id10) is None
        assert artifact_rename._bullet_id6(bad_digit_id10) is None

    def test_bullet_id6_rejects_embedded_newline_value(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            artifact_rename,
            "_metadata_bullets",
            lambda _text: {"Id": f"{ID10_PRIMARY}\n"},
        )
        assert artifact_rename._bullet_id6("ignored") is None

    def test_read_existing_id6_yaml_bullet_and_prompt_comment(
        self, tmp_path: Path
    ) -> None:
        yaml_id10 = tmp_path / "yaml_id10.ipd.md"
        yaml_id10.write_text(
            f"---\nid: {ID10_PRIMARY}\nstatus: draft\n---\n# Body\n",
            encoding="utf-8",
        )
        assert artifact_rename._read_existing_id6(yaml_id10, "plans") == ID10_PRIMARY

        yaml_id6 = tmp_path / "yaml_id6.ipd.md"
        yaml_id6.write_text(
            f"---\nid: {ID6_LEGACY}\nstatus: draft\n---\n# Body\n",
            encoding="utf-8",
        )
        assert artifact_rename._read_existing_id6(yaml_id6, "plans") == ID6_LEGACY

        yaml_upper = tmp_path / "yaml_upper.ipd.md"
        yaml_upper.write_text(
            "---\nid: 43BIM-TOX82\nstatus: draft\n---\n# Body\n",
            encoding="utf-8",
        )
        assert artifact_rename._read_existing_id6(yaml_upper, "plans") is None

        yaml_newline = tmp_path / "yaml_newline.ipd.md"
        yaml_newline.write_text(
            '---\nid: "43bim-tox82\\n"\nstatus: draft\n---\n# Body\n',
            encoding="utf-8",
        )
        assert artifact_rename._read_existing_id6(yaml_newline, "plans") is None

        bullet_id10 = tmp_path / "bullet_id10.ipd.md"
        bullet_id10.write_text(
            f"# Plan\n\n- Id: {ID10_PRIMARY}\n- Status: draft\n",
            encoding="utf-8",
        )
        assert artifact_rename._read_existing_id6(bullet_id10, "plans") == ID10_PRIMARY

        prompt_id10 = tmp_path / "prompt_id10.prompt.md"
        prompt_id10.write_text(
            f"<!-- aw-prompt: Id: {ID10_PRIMARY} | Status: pending -->\n# Prompt\n",
            encoding="utf-8",
        )
        assert (
            artifact_rename._read_existing_id6(prompt_id10, "prompts") == ID10_PRIMARY
        )

        prompt_id6 = tmp_path / "prompt_id6.prompt.md"
        prompt_id6.write_text(
            f"<!-- aw-prompt: Id: {ID6_LEGACY} | Status: pending -->\n# Prompt\n",
            encoding="utf-8",
        )
        assert artifact_rename._read_existing_id6(prompt_id6, "prompts") == ID6_LEGACY

        prompt_upper = tmp_path / "prompt_upper.prompt.md"
        prompt_upper.write_text(
            "<!-- aw-prompt: Id: 43BIM-TOX82 | Status: pending -->\n# Prompt\n",
            encoding="utf-8",
        )
        assert artifact_rename._read_existing_id6(prompt_upper, "prompts") is None

    def test_existing_type_id6s_collects_id10_and_id6(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        repo = _make_v2_repo(tmp_path, monkeypatch)
        prompts_dir = repo / ".aw" / "records" / "prompts" / "pending"
        prompts_dir.mkdir(parents=True, exist_ok=True)
        (prompts_dir / f"20261204-demo-01-{ID10_PRIMARY}-p1.prompt.md").write_text(
            f"<!-- aw-prompt: Id: {ID10_PRIMARY} | Status: pending -->\n# P1\n",
            encoding="utf-8",
        )
        (prompts_dir / "legacy_unclustered.prompt.md").write_text(
            f"<!-- aw-prompt: Id: {ID10_ALT} | Status: pending -->\n# P2\n",
            encoding="utf-8",
        )
        (prompts_dir / "legacy_id6.prompt.md").write_text(
            f"<!-- aw-prompt: Id: {ID6_LEGACY} | Status: pending -->\n# P3\n",
            encoding="utf-8",
        )
        (prompts_dir / "malformed.prompt.md").write_text(
            "<!-- aw-prompt: Id: 43BIM-TOX82 | Status: pending -->\n# Bad\n",
            encoding="utf-8",
        )

        found = artifact_rename._existing_type_id6s(repo, "prompts")
        assert ID10_PRIMARY in found
        assert ID10_ALT in found
        assert ID6_LEGACY in found
        assert "43BIM-TOX82" not in found


# --------------------------------------------------------------------------------------
# 2. cli.py find, describe, collision, and prompt readers
# --------------------------------------------------------------------------------------


class TestCliFindAndDescribe:
    """Dual-format CLI lookups, normalization, pass-through, collisions, and strict reads."""

    def test_find_resolves_canonical_compact_flag_and_legacy(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        repo = _make_v2_repo(tmp_path, monkeypatch)
        plan_id10 = _create_record(
            repo,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            dest_rel=f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-sample.ipd.md",
            fields={
                "status": "approved",
                "set": "artifact-ids",
                "order": 1,
                "title": "ID10 sample plan",
                "plan_role": "child",
                "scope_paths": ["a.py"],
                "item_dependencies": "none",
            },
            body=_plan_body("ID10 sample plan"),
        )
        plan_id6 = _create_record(
            repo,
            artifact_id=ID6_LEGACY,
            record_type="ipd",
            dest_rel=f"plans/pending/20261204-legacy-01-{ID6_LEGACY}-sample.ipd.md",
            fields={
                "status": "approved",
                "set": "legacy",
                "order": 1,
                "title": "Legacy sample plan",
                "plan_role": "child",
                "scope_paths": ["b.py"],
                "item_dependencies": "none",
            },
            body=_plan_body("Legacy sample plan"),
        )
        spec_id10 = _create_record(
            repo,
            artifact_id=ID10_SPEC,
            record_type="spec",
            dest_rel=f"specs/20261204-artifact-ids-01-{ID10_SPEC}-sample.spec.md",
            fields={
                "status": "approved",
                "set": "artifact-ids",
                "order": 1,
                "title": "ID10 spec",
            },
            body="# Spec\n",
        )
        res_id10 = _create_record(
            repo,
            artifact_id=ID10_RESEARCH,
            record_type="research",
            dest_rel=f"research/20261204-artifact-ids-01-{ID10_RESEARCH}-sample.research.md",
            fields={
                "status": "open",
                "set": "artifact-ids",
                "order": 1,
                "title": "ID10 research",
            },
            body="# Research\n",
        )

        # Canonical positional lookup
        rc = cli.main(["find", "plans", ID10_PRIMARY, "--paths", "--dir", str(repo)])
        out = capsys.readouterr().out.strip()
        assert rc == 0
        assert out.endswith(plan_id10.name)

        # Compact positional lookup
        rc = cli.main(
            ["find", "plans", ID10_PRIMARY_COMPACT, "--paths", "--dir", str(repo)]
        )
        out = capsys.readouterr().out.strip()
        assert rc == 0
        assert out.endswith(plan_id10.name)

        # Compact --id lookup across plans, specs, and research
        for record_type, flag_id, expected_path in (
            ("plans", ID10_PRIMARY_COMPACT, plan_id10),
            ("specs", ID10_SPEC_COMPACT, spec_id10),
            ("research", ID10_RESEARCH_COMPACT, res_id10),
            ("plans", ID6_LEGACY, plan_id6),
        ):
            rc = cli.main(
                [
                    "find",
                    record_type,
                    "--id",
                    flag_id,
                    "--paths",
                    "--dir",
                    str(repo),
                ]
            )
            out = capsys.readouterr().out.strip()
            assert rc == 0
            assert out.endswith(expected_path.name), (record_type, flag_id, out)

        # Malformed --id with trailing newline matches nothing
        rc = cli.main(
            [
                "find",
                "plans",
                "--id",
                f"{ID10_PRIMARY}\n",
                "--paths",
                "--dir",
                str(repo),
            ]
        )
        out = capsys.readouterr().out.strip()
        assert rc == 0
        assert out == ""

        # Non-normalizable prefix token passes through to stem/substring rung
        rc = cli.main(["find", "plans", "43bim-tox8", "--paths", "--dir", str(repo)])
        out = capsys.readouterr().out.strip()
        assert rc == 0
        assert out.endswith(plan_id10.name)

        # Legacy positional lookup still resolves
        rc = cli.main(["find", "plans", ID6_LEGACY, "--paths", "--dir", str(repo)])
        out = capsys.readouterr().out.strip()
        assert rc == 0
        assert out.endswith(plan_id6.name)

    @pytest.mark.core
    def test_find_db_first_raw_token_newline_does_not_hit_match_id6(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        repo = _make_v2_repo(tmp_path, monkeypatch)
        _create_record(
            repo,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            dest_rel=f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-sample.ipd.md",
            fields={
                "status": "approved",
                "set": "artifact-ids",
                "order": 1,
                "title": "ID10 sample plan",
                "plan_role": "child",
                "scope_paths": ["a.py"],
                "item_dependencies": "none",
            },
            body=_plan_body("ID10 sample plan"),
        )
        ctx = artifact_meta.legacy_context(repo)
        records_root_res = Path(ctx.logical_roots["records"]).resolve()
        res_clean = cli._resolve_find_selectors_db_first(
            repo,
            ["plans"],
            [ID10_PRIMARY_COMPACT],
            ctx=ctx,
            records_root_res=records_root_res,
            scan_repo_res=repo,
        )
        _, matches_clean, _, _ = res_clean["plans"]
        assert len(matches_clean) == 1
        assert matches_clean[0].kind == "id6"

        # Trailing newline fails normalize_artifact_id_lookup(raw_tok), so MATCH_ID6 is skipped
        res_nl = cli._resolve_find_selectors_db_first(
            repo,
            ["plans"],
            [f"{ID10_PRIMARY}\n"],
            ctx=ctx,
            records_root_res=records_root_res,
            scan_repo_res=repo,
        )
        _, matches_nl, _, _ = res_nl["plans"]
        assert all(m.kind != "id6" for m in matches_nl)

    @pytest.mark.core
    def test_find_compact_lookup_detects_id_collision(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        repo = _make_v2_repo(tmp_path, monkeypatch)
        plans_pending = repo / ".aw" / "records" / "plans" / "pending"
        plans_executed = repo / ".aw" / "records" / "plans" / "executed"
        plans_pending.mkdir(parents=True, exist_ok=True)
        plans_executed.mkdir(parents=True, exist_ok=True)

        # Two plans claiming the same id10 (and two claiming a legacy id6)
        (plans_pending / f"20261204-col-01-{ID10_PRIMARY}-first.ipd.md").write_text(
            f"---\nid: {ID10_PRIMARY}\nstatus: draft\n---\n# First\n",
            encoding="utf-8",
        )
        (plans_executed / f"20261204-col-01-{ID10_PRIMARY}-second.ipd.md").write_text(
            f"---\nid: {ID10_PRIMARY}\nstatus: executed\n---\n# Second\n",
            encoding="utf-8",
        )
        (plans_pending / f"20261204-col-02-{ID6_LEGACY}-first.ipd.md").write_text(
            f"---\nid: {ID6_LEGACY}\nstatus: draft\n---\n# First legacy\n",
            encoding="utf-8",
        )
        (plans_executed / f"20261204-col-02-{ID6_LEGACY}-second.ipd.md").write_text(
            f"---\nid: {ID6_LEGACY}\nstatus: executed\n---\n# Second legacy\n",
            encoding="utf-8",
        )

        # Compact id10 lookup must still trigger find.id6-collision
        rc = cli.main(
            ["find", "all", ID10_PRIMARY_COMPACT, "--agent", "--dir", str(repo)]
        )
        captured = capsys.readouterr()
        assert rc == 0
        lines = [ln for ln in captured.out.splitlines() if ln.strip()]
        summary = json.loads(lines[-1])
        assert summary["kind"] == "summary"
        diags = summary.get("diagnostics", [])
        assert any(d.get("rule") == "find.id6-collision" for d in diags), diags
        assert any(ID10_PRIMARY in d.get("detail", "") for d in diags), diags

        # Legacy id6 collision still triggers too
        rc = cli.main(["find", "all", ID6_LEGACY, "--agent", "--dir", str(repo)])
        captured = capsys.readouterr()
        assert rc == 0
        lines = [ln for ln in captured.out.splitlines() if ln.strip()]
        summary = json.loads(lines[-1])
        assert any(
            d.get("rule") == "find.id6-collision"
            for d in summary.get("diagnostics", [])
        )

    def test_describe_and_prompt_readers_and_artifact_core_id6(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        repo = _make_v2_repo(tmp_path, monkeypatch)
        prompt_p = _create_record(
            repo,
            artifact_id=ID10_PROMPT,
            record_type="prompt",
            dest_rel=f"prompts/pending/20261204-demo-01-{ID10_PROMPT}-prompt.prompt.md",
            fields={"status": "pending", "set": "demo", "order": 1},
            body="# Prompt body\n",
        )
        legacy_p = _create_record(
            repo,
            artifact_id=ID6_ALT,
            record_type="prompt",
            dest_rel=f"prompts/pending/20261204-demo-02-{ID6_ALT}-prompt.prompt.md",
            fields={"status": "pending", "set": "demo", "order": 2},
            body="# Legacy prompt body\n",
        )

        # Prompt file-read helper accepts canonical id10 and legacy id6, rejects uppercase
        assert (
            cli._find_prompt_id6(
                prompt_p, prompt_p.read_text(encoding="utf-8"), "prompts"
            )
            == ID10_PROMPT
        )
        assert (
            cli._find_prompt_id6(
                legacy_p, legacy_p.read_text(encoding="utf-8"), "prompts"
            )
            == ID6_ALT
        )
        bad_prompt = tmp_path / "unclustered.prompt.md"
        bad_text = "<!-- aw-prompt: Id: 43BIM-TOX82 | Status: pending -->\n# Bad\n"
        assert cli._find_prompt_id6(bad_prompt, bad_text, "prompts") is None

        # _artifact_core_id6 accepts canonical id10 and legacy id6, rejects malformed
        assert cli._artifact_core_id6(ID10_PRIMARY) is True
        assert cli._artifact_core_id6(ID6_LEGACY) is True
        assert cli._artifact_core_id6(ID10_PRIMARY_COMPACT) is False
        assert cli._artifact_core_id6(f"{ID10_PRIMARY}\n") is False

        # aw describe resolves id10 via compact lookup and legacy id6
        rc = cli.main(
            [
                "describe",
                ID10_PROMPT.replace("-", "").upper(),
                "--summary",
                "Updated prompt summary",
                "--apply",
                "--dir",
                str(repo),
            ]
        )
        _ = capsys.readouterr()
        assert rc == 0
        st_id10 = artifact_meta.read(
            ID10_PROMPT, project_context=meta_cli.meta_context(repo)
        )
        assert st_id10.short_description == "Updated prompt summary"

        rc = cli.main(
            [
                "describe",
                ID6_ALT,
                "--summary",
                "Legacy prompt summary",
                "--apply",
                "--dir",
                str(repo),
            ]
        )
        _ = capsys.readouterr()
        assert rc == 0
        st_id6 = artifact_meta.read(
            ID6_ALT, project_context=meta_cli.meta_context(repo)
        )
        assert st_id6.short_description == "Legacy prompt summary"


# --------------------------------------------------------------------------------------
# 3. Pre-commit hooks
# --------------------------------------------------------------------------------------


class TestPreCommitHooks:
    """Dual-format support and strict confinement for all three pre-commit hooks."""

    def test_meta_log_append_gate_id10_and_id6_and_refusals(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        repo = _make_v2_repo(tmp_path, monkeypatch, with_git=True)
        meta_dir = repo / ".aw" / "records" / "meta"

        # Seed committed id10 and legacy id6 logs
        for aid in (ID10_PRIMARY, ID6_LEGACY):
            ev1 = _create_log_event(aid)
            log_file = meta_dir / f"{aid}.jsonl"
            _write_lf(log_file, artifact_meta.encode_event(ev1))
            _git(repo, "add", f".aw/records/meta/{aid}.jsonl")
        _git(repo, "commit", "-q", "-m", "seed logs")

        # 1. Valid append to id10 and legacy id6 -> accepted
        for aid in (ID10_PRIMARY, ID6_LEGACY):
            ev1 = _create_log_event(aid)
            ev2 = _note_event(seq=2, append=2, msg=f"note for {aid}")
            _write_lf(
                meta_dir / f"{aid}.jsonl",
                artifact_meta.encode_event(ev1) + artifact_meta.encode_event(ev2),
            )
            _git(repo, "add", f".aw/records/meta/{aid}.jsonl")
        assert meta_log_append_gate.staged_log_messages(repo) == []

        # 2. Non-append rewrite of meta/43bim-tox82.jsonl -> refused
        rewritten = _create_log_event(ID10_PRIMARY)
        rewritten["fields"] = dict(rewritten["fields"], order=99)
        _write_lf(
            meta_dir / f"{ID10_PRIMARY}.jsonl",
            artifact_meta.encode_event(rewritten),
        )
        _git(repo, "add", f".aw/records/meta/{ID10_PRIMARY}.jsonl")
        msgs = meta_log_append_gate.staged_log_messages(repo)
        assert msgs
        assert any(f".aw/records/meta/{ID10_PRIMARY}.jsonl" in m for m in msgs)

        # Reset staged valid logs before testing invalid stems
        _git(repo, "reset", "-q", "HEAD", "--", ".aw/records/meta")
        _git(repo, "checkout", "-q", "HEAD", "--", ".aw/records/meta")

        # 3. Uppercase stem 99XYZ-ABC12 -> refused with <id>.jsonl filename message
        # Use a stem distinct from committed 43bim-tox82.jsonl so case-insensitive filesystems
        # (macOS APFS, Windows NTFS) stage a genuinely new uppercase path instead of overwriting.
        upper_stem = "99XYZ-ABC12"
        upper_log = meta_dir / f"{upper_stem}.jsonl"
        _write_lf(
            upper_log, artifact_meta.encode_event(_create_log_event(ID10_PRIMARY))
        )
        _git(repo, "add", f".aw/records/meta/{upper_stem}.jsonl")
        msgs_upper = meta_log_append_gate.staged_log_messages(repo)
        assert len(msgs_upper) == 1
        assert "<id>.jsonl" in msgs_upper[0]
        assert upper_stem in msgs_upper[0]
        _git(repo, "rm", "-q", "-f", f".aw/records/meta/{upper_stem}.jsonl")

        # 4. Nested subdir stem sub/43bim-tox82 -> refused with <id>.jsonl filename message
        sub_log = meta_dir / "sub" / f"{ID10_PRIMARY}.jsonl"
        _write_lf(sub_log, artifact_meta.encode_event(_create_log_event(ID10_PRIMARY)))
        _git(repo, "add", f".aw/records/meta/sub/{ID10_PRIMARY}.jsonl")
        msgs_sub = meta_log_append_gate.staged_log_messages(repo)
        assert len(msgs_sub) == 1
        assert "<id>.jsonl" in msgs_sub[0]
        assert f"sub/{ID10_PRIMARY}" in msgs_sub[0]
        _git(repo, "rm", "-q", "-f", f".aw/records/meta/sub/{ID10_PRIMARY}.jsonl")

        # 5. Path-traversal stem ../43bim-tox82 -> refused with <id>.jsonl filename message
        monkeypatch.setattr(
            meta_log_append_gate,
            "_staged_meta_logs",
            lambda _root, _ctx: (
                repo,
                ".aw/records/meta/",
                [f".aw/records/meta/../{ID10_PRIMARY}.jsonl"],
            ),
        )
        msgs_trav = meta_log_append_gate.staged_log_messages(repo)
        assert len(msgs_trav) == 1
        assert "<id>.jsonl" in msgs_trav[0]
        assert f"../{ID10_PRIMARY}" in msgs_trav[0]

    def test_executed_transition_gate_id10_and_id6(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert (
            executed_transition_gate._plan_id_of(
                f"---\nid: {ID10_PRIMARY}\nstatus: approved\n---\n# Plan\n"
            )
            == ID10_PRIMARY
        )
        assert (
            executed_transition_gate._plan_id_of(
                f"---\nid: {ID6_LEGACY}\nstatus: approved\n---\n# Plan\n"
            )
            == ID6_LEGACY
        )
        assert (
            executed_transition_gate._plan_id_of(
                "---\nid: 43BIM-TOX82\nstatus: approved\n---\n# Plan\n"
            )
            is None
        )

        # Full staged check on a git repo with an id10 plan and its meta/<id10>.jsonl log
        repo = _make_v2_repo(tmp_path, monkeypatch, with_git=True)
        plan_p = _create_record(
            repo,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            dest_rel=f"plans/pending/20261204-demo-01-{ID10_PRIMARY}-sample.ipd.md",
            fields={
                "status": "approved",
                "set": "demo",
                "order": 1,
                "title": "ID10 plan",
                "plan_role": "child",
                "scope_paths": ["x.py"],
                "item_dependencies": "none",
            },
            body=_plan_body("ID10 plan"),
        )
        _git(repo, "add", ".aw/records")
        _git(repo, "commit", "-q", "-m", "seed approved id10 plan")

        # Ordinary non-transition staged edit -> passes
        plan_p.write_text(
            plan_p.read_text(encoding="utf-8") + "\n<!-- note -->\n", encoding="utf-8"
        )
        _git(repo, "add", str(plan_p.relative_to(repo)))
        rc_ok, msgs_ok = executed_transition_gate.check(repo)
        assert rc_ok == 0
        assert msgs_ok == []

        # Hand-staged status flip to executed without finalize journal -> refused naming id10
        plan_p.write_text(
            plan_p.read_text(encoding="utf-8").replace(
                "status: approved", "status: executed", 1
            ),
            encoding="utf-8",
        )
        _git(repo, "add", str(plan_p.relative_to(repo)))
        rc_refuse, msgs_refuse = executed_transition_gate.check(repo)
        assert rc_refuse == 1
        assert any(ID10_PRIMARY in m for m in msgs_refuse), msgs_refuse

    def test_ipd_dependency_statement_gate_id10_and_id6(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        repo = _make_v2_repo(
            tmp_path,
            monkeypatch,
            with_git=True,
            extra_config={"dependency_schema_cutover": {"date": "2020-01-01"}},
        )
        dep_plan = _create_record(
            repo,
            artifact_id=ID10_ALT,
            record_type="ipd",
            dest_rel=f"plans/pending/20261204-demo-01-{ID10_ALT}-prereq.ipd.md",
            fields={
                "status": "approved",
                "set": "demo",
                "order": 1,
                "title": "Prereq plan",
                "plan_role": "child",
                "scope_paths": ["a.py"],
                "item_dependencies": "none",
            },
            body=_plan_body("Prereq plan"),
        )
        child_plan = _create_record(
            repo,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            dest_rel=f"plans/pending/20261204-demo-02-{ID10_PRIMARY}-child.ipd.md",
            fields={
                "status": "approved",
                "set": "demo",
                "order": 2,
                "title": "Child plan",
                "plan_role": "child",
                "scope_paths": ["b.py"],
                "item_dependencies": f"executed:{ID10_ALT}",
            },
            body=_plan_body("Child plan"),
        )
        legacy_plan = _create_record(
            repo,
            artifact_id=ID6_LEGACY,
            record_type="ipd",
            dest_rel=f"plans/pending/20261204-demo-03-{ID6_LEGACY}-legacy.ipd.md",
            fields={
                "status": "approved",
                "set": "demo",
                "order": 3,
                "title": "Legacy plan",
                "plan_role": "child",
                "scope_paths": ["c.py"],
                "item_dependencies": f"executed:{ID10_PRIMARY}",
            },
            body=_plan_body("Legacy plan"),
        )
        assert dep_plan.is_file() and child_plan.is_file() and legacy_plan.is_file()
        _git(repo, "add", ".aw/records", ".aw/config")
        rc_ok, msgs_ok = ipd_dependency_statement_gate.check(repo)
        assert rc_ok == 0, msgs_ok
        assert msgs_ok == []
        _git(repo, "commit", "-q", "-m", "seed valid dependency graph")

        # Stage ONLY meta/43bim-tox82.jsonl with a dangling dependency edge -> overlay must catch it
        log_path = repo / ".aw" / "records" / "meta" / f"{ID10_PRIMARY}.jsonl"
        lines = log_path.read_text(encoding="utf-8").splitlines()
        bad_ev = {
            "v": 1,
            "seq": len(lines) + 1,
            "append": len(lines) + 1,
            "at": "2026-12-04T12:05:00Z",
            "actor": {"tool": "aw set"},
            "op": "set",
            "fields": {"item_dependencies": "executed:99kaf-pod99"},
        }
        _write_lf(
            log_path, "\n".join(lines) + "\n" + artifact_meta.encode_event(bad_ev)
        )
        _git(repo, "add", f".aw/records/meta/{ID10_PRIMARY}.jsonl")

        overlay_states, _statuses, _corrupt = (
            ipd_dependency_statement_gate._staged_ipd_overlay(repo)
        )
        assert str(child_plan.resolve()) in overlay_states
        rc_bad, msgs_bad = ipd_dependency_statement_gate.check(repo)
        assert rc_bad == 1
        assert any(ipd_schema.RULE_IPD_DEP_DANGLING in m for m in msgs_bad), msgs_bad


# --------------------------------------------------------------------------------------
# 4. doctor diagnostics
# --------------------------------------------------------------------------------------


@pytest.mark.core
class TestDoctorDiagnostics:
    """Dual-format extraction and remediation in doctor.py."""

    def test_extract_record_id6_declared_filename_and_rejects_suffix(
        self, tmp_path: Path
    ) -> None:
        # Record declaring id10
        p_decl = tmp_path / "custom-plan.ipd.md"
        p_decl.write_text(
            f"---\nid: {ID10_PRIMARY}\nstatus: draft\n---\n# Body\n",
            encoding="utf-8",
        )
        assert doctor._extract_record_id6(str(p_decl), tmp_path) == ID10_PRIMARY

        # Clustered filename only (file need not exist)
        clustered_rel = f".aw/records/plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-slug.ipd.md"
        assert doctor._extract_record_id6(clustered_rel, tmp_path) == ID10_PRIMARY

        # Reject extra trailing character 43bim-tox82x (both declared and filename)
        p_extra = tmp_path / "extra-char.ipd.md"
        p_extra.write_text(
            f"---\nid: {ID10_PRIMARY}x\nstatus: draft\n---\n# Body\n",
            encoding="utf-8",
        )
        assert doctor._extract_record_id6(str(p_extra), tmp_path) is None
        assert (
            doctor._extract_record_id6(
                f".aw/records/plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}x-slug.ipd.md",
                tmp_path,
            )
            is None
        )

        # Legacy id6 declared and filename
        p_legacy = tmp_path / "legacy.ipd.md"
        p_legacy.write_text(
            f"---\nid: {ID6_LEGACY}\nstatus: draft\n---\n# Body\n",
            encoding="utf-8",
        )
        assert doctor._extract_record_id6(str(p_legacy), tmp_path) == ID6_LEGACY
        assert (
            doctor._extract_record_id6(
                f".aw/records/plans/pending/20261204-demo-01-{ID6_LEGACY}-slug.ipd.md",
                tmp_path,
            )
            == ID6_LEGACY
        )

    def test_build_remediation_backlog_transition_id10_and_id6(
        self, tmp_path: Path
    ) -> None:
        drift_id10 = artifact_core.Drift(
            location=".aw/records/backlog/open/unclustered.md",
            rule="check.staged-illegal-backlog-transition",
            detail=f"staged illegal transition of item '{ID10_PRIMARY}'",
        )
        rem_id10 = doctor.build_remediation(drift_id10, tmp_path)
        assert f"aw backlog set <status> {ID10_PRIMARY}" in rem_id10.summary_fix
        assert f"aw backlog set <status> {ID10_PRIMARY}" in rem_id10.detailed_fix

        drift_id10_status = artifact_core.Drift(
            location=".aw/records/backlog/open/unclustered.md",
            rule="check.staged-illegal-backlog-transition",
            detail=f"item '{ID10_PRIMARY}' transitioned to 'done'",
        )
        rem_id10_status = doctor.build_remediation(drift_id10_status, tmp_path)
        assert f"aw backlog set done {ID10_PRIMARY}" in rem_id10_status.summary_fix

        drift_id6 = artifact_core.Drift(
            location=".aw/records/backlog/open/unclustered.md",
            rule="check.staged-illegal-backlog-transition",
            detail=f"item '{ID6_LEGACY}' transitioned to 'graduated'",
        )
        rem_id6 = doctor.build_remediation(drift_id6, tmp_path)
        assert f"aw backlog set graduated {ID6_LEGACY}" in rem_id6.summary_fix


# --------------------------------------------------------------------------------------
# 5. production_checks
# --------------------------------------------------------------------------------------


class TestProductionChecks:
    """Dual-format helpers and graduation legitimacy in production_checks.py."""

    @pytest.mark.core
    def test_plan_id_from_state_hyphenated_id10_and_legacy_id6(self) -> None:
        id10_path = Path(f"20261204-artifact-ids-01-{ID10_PRIMARY}-slug.ipd.md")
        id6_path = Path(f"20261204-demo-01-{ID6_LEGACY}-slug.ipd.md")

        # Filename fallback without state
        assert production_checks._plan_id_from_state(None, id10_path) == ID10_PRIMARY
        assert production_checks._plan_id_from_state(None, id6_path) == ID6_LEGACY
        assert (
            production_checks._plan_id_from_state(None, Path("unclustered.ipd.md"))
            == "unclustered.ipd"
        )

        # State with canonical id10 / loose_id / malformed rejected
        st_id10 = SimpleNamespace(id_derived=False, id6=ID10_PRIMARY, loose_id=None)
        assert (
            production_checks._plan_id_from_state(st_id10, Path("other.ipd.md"))
            == ID10_PRIMARY
        )
        st_loose = SimpleNamespace(id_derived=True, id6="", loose_id=ID10_ALT)
        assert (
            production_checks._plan_id_from_state(st_loose, Path("other.ipd.md"))
            == ID10_ALT
        )
        st_bad = SimpleNamespace(id_derived=False, id6="43BIM-TOX82", loose_id=None)
        assert production_checks._plan_id_from_state(st_bad, id10_path) == ID10_PRIMARY

    def test_find_spec_and_backlog_state_and_read_plan_state_id10_and_id6(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        repo = _make_v2_repo(tmp_path, monkeypatch)
        spec_id10 = _create_record(
            repo,
            artifact_id=ID10_SPEC,
            record_type="spec",
            dest_rel=f"specs/20261204-artifact-ids-01-{ID10_SPEC}-sample.spec.md",
            fields={
                "status": "approved",
                "set": "artifact-ids",
                "order": 1,
                "title": "ID10 Spec",
            },
            body="# Spec\n",
        )
        spec_id6 = _create_record(
            repo,
            artifact_id=ID6_SPEC,
            record_type="spec",
            dest_rel=f"specs/20261204-demo-01-{ID6_SPEC}-legacy.spec.md",
            fields={
                "status": "approved",
                "set": "demo",
                "order": 1,
                "title": "Legacy Spec",
            },
            body="# Legacy Spec\n",
        )
        bkl_id10 = _create_record(
            repo,
            artifact_id=ID10_BACKLOG,
            record_type="backlog",
            dest_rel=f"backlog/open/20261204-artifact-ids-01-{ID10_BACKLOG}-item.md",
            fields={
                "status": "open",
                "set": "artifact-ids",
                "priority": "medium",
                "work_kind": "feature",
                "summary": "ID10 backlog item",
            },
            body="# Backlog\n",
        )
        bkl_id6 = _create_record(
            repo,
            artifact_id=ID6_BACKLOG,
            record_type="backlog",
            dest_rel=f"backlog/open/20261204-demo-01-{ID6_BACKLOG}-item.md",
            fields={
                "status": "open",
                "set": "demo",
                "priority": "medium",
                "work_kind": "feature",
                "summary": "Legacy backlog item",
            },
            body="# Legacy Backlog\n",
        )
        plan_id10 = _create_record(
            repo,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            dest_rel=f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-plan.ipd.md",
            fields={
                "status": "approved",
                "set": "artifact-ids",
                "order": 1,
                "title": "ID10 plan",
                "plan_role": "child",
                "scope_paths": ["x.py"],
                "item_dependencies": "none",
            },
            body=_plan_body("ID10 plan"),
        )

        st_s10, p_s10 = production_checks._find_spec_state_and_path(repo, ID10_SPEC)
        assert st_s10 is not None and st_s10.id6 == ID10_SPEC
        assert p_s10 is not None and p_s10.resolve() == spec_id10.resolve()

        st_s6, p_s6 = production_checks._find_spec_state_and_path(repo, ID6_SPEC)
        assert st_s6 is not None and st_s6.id6 == ID6_SPEC
        assert p_s6 is not None and p_s6.resolve() == spec_id6.resolve()

        st_b10, p_b10 = production_checks._find_backlog_state_and_path(
            repo, ID10_BACKLOG
        )
        assert st_b10 is not None and st_b10.id6 == ID10_BACKLOG
        assert p_b10 is not None and p_b10.resolve() == bkl_id10.resolve()

        st_b6, p_b6 = production_checks._find_backlog_state_and_path(repo, ID6_BACKLOG)
        assert st_b6 is not None and st_b6.id6 == ID6_BACKLOG
        assert p_b6 is not None and p_b6.resolve() == bkl_id6.resolve()

        st_p10 = production_checks._read_plan_state(repo, plan_id10)
        assert st_p10 is not None and st_p10.id6 == ID10_PRIMARY

        # Companion-staged state reader directly against the records root
        st_staged = production_checks._read_staged_state(
            repo, repo / ".aw" / "records", plan_id10, record_type="ipd"
        )
        assert st_staged is not None and st_staged.id6 == ID10_PRIMARY

    def test_backlog_graduate_legitimacy_accepts_id10_legacy_and_run_id_shapes(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # 1. Message naming only id10 (43bim-tox82), with NO legacy 6-char word or run-id
        repo_id10 = _make_v2_repo(
            tmp_path, monkeypatch, name="repo_id10", with_git=True
        )
        _create_record(
            repo_id10,
            artifact_id=ID10_BACKLOG,
            record_type="backlog",
            dest_rel=f"backlog/open/20261204-artifact-ids-01-{ID10_BACKLOG}-item.md",
            fields={
                "status": "open",
                "set": "artifact-ids",
                "priority": "high",
                "work_kind": "feature",
                "summary": "Graduate to id10 plan",
            },
            body="# Backlog\n",
        )
        _create_record(
            repo_id10,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            dest_rel=f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-plan.ipd.md",
            fields={
                "status": "to-review",
                "set": "artifact-ids",
                "order": 1,
                "title": "Graduated id10 plan",
                "plan_role": "child",
                "scope_paths": ["x.py"],
                "item_dependencies": "none",
                "from_backlog": ID10_BACKLOG,
            },
            body=_plan_body("Graduated id10 plan"),
        )
        _git(repo_id10, "add", ".aw/records")
        _git(repo_id10, "commit", "-q", "-m", "handoff")
        handoff_sha = _git(repo_id10, "rev-parse", "HEAD").strip()

        # Append graduation transition whose message has only short words + 43bim-tox82
        ctx_id10 = check_engine._git_read_at_context(repo_id10)
        bkl_src = (
            repo_id10
            / ".aw"
            / "records"
            / "backlog"
            / "open"
            / f"20261204-artifact-ids-01-{ID10_BACKLOG}-item.md"
        )
        bkl_dst = (
            repo_id10
            / ".aw"
            / "records"
            / "backlog"
            / "graduated"
            / f"20261204-artifact-ids-01-{ID10_BACKLOG}-item.md"
        )
        bkl_dst.parent.mkdir(parents=True, exist_ok=True)
        bkl_src.replace(bkl_dst)
        bkl_dst.write_text(
            bkl_dst.read_text(encoding="utf-8").replace(
                "status: open", "status: graduated", 1
            ),
            encoding="utf-8",
        )
        res = artifact_meta.append(
            ID10_BACKLOG,
            [
                {
                    "op": "transition",
                    "from": "open",
                    "to": "graduated",
                    "path": f"backlog/graduated/20261204-artifact-ids-01-{ID10_BACKLOG}-item.md",
                    "message": f"to {ID10_PRIMARY}",
                },
            ],
            project_context=ctx_id10,
        )
        assert res.get("committed"), res
        _git(repo_id10, "add", "-A")
        _git(repo_id10, "commit", "-q", "-m", "graduate to id10")

        assert (
            production_checks.backlog_graduate_legitimacy(
                repo_id10,
                ID10_BACKLOG,
                handoff_commit=handoff_sha,
                status_before="open",
            )
            == []
        )

        # 2. Legacy id6 message shape and run-id message shape still pass
        for case_name, msg_text in (
            ("legacy_id6", f"to {ID6_PLAN}"),
            ("run_id", "by run-01"),
        ):
            repo_case = _make_v2_repo(
                tmp_path, monkeypatch, name=f"repo_{case_name}", with_git=True
            )
            _create_record(
                repo_case,
                artifact_id=ID6_BACKLOG,
                record_type="backlog",
                dest_rel=f"backlog/open/20261204-demo-01-{ID6_BACKLOG}-item.md",
                fields={
                    "status": "open",
                    "set": "demo",
                    "priority": "high",
                    "work_kind": "feature",
                    "summary": "Legacy item",
                },
                body="# Backlog\n",
            )
            _git(repo_case, "add", ".aw/records")
            _git(repo_case, "commit", "-q", "-m", "handoff")
            sha_case = _git(repo_case, "rev-parse", "HEAD").strip()

            src_p = (
                repo_case
                / ".aw"
                / "records"
                / "backlog"
                / "open"
                / f"20261204-demo-01-{ID6_BACKLOG}-item.md"
            )
            dst_p = (
                repo_case
                / ".aw"
                / "records"
                / "backlog"
                / "graduated"
                / f"20261204-demo-01-{ID6_BACKLOG}-item.md"
            )
            dst_p.parent.mkdir(parents=True, exist_ok=True)
            src_p.replace(dst_p)
            dst_p.write_text(
                dst_p.read_text(encoding="utf-8").replace(
                    "status: open", "status: graduated", 1
                ),
                encoding="utf-8",
            )
            res_c = artifact_meta.append(
                ID6_BACKLOG,
                [
                    {
                        "op": "transition",
                        "from": "open",
                        "to": "graduated",
                        "path": f"backlog/graduated/20261204-demo-01-{ID6_BACKLOG}-item.md",
                        "message": msg_text,
                    },
                ],
                project_context=check_engine._git_read_at_context(repo_case),
            )
            assert res_c.get("committed"), res_c
            _git(repo_case, "add", "-A")
            _git(repo_case, "commit", "-q", "-m", "graduate")
            assert (
                production_checks.backlog_graduate_legitimacy(
                    repo_case,
                    ID6_BACKLOG,
                    handoff_commit=sha_case,
                    status_before="open",
                )
                == []
            )

        # 3. Missing any ID or run-id -> refused with BACKLOG-GRADUATE-LEGITIMACY
        repo_bad = _make_v2_repo(tmp_path, monkeypatch, name="repo_bad", with_git=True)
        _create_record(
            repo_bad,
            artifact_id=ID10_BACKLOG,
            record_type="backlog",
            dest_rel=f"backlog/open/20261204-artifact-ids-01-{ID10_BACKLOG}-item.md",
            fields={
                "status": "open",
                "set": "artifact-ids",
                "priority": "high",
                "work_kind": "feature",
                "summary": "Bad graduate message",
            },
            body="# Backlog\n",
        )
        _git(repo_bad, "add", ".aw/records")
        _git(repo_bad, "commit", "-q", "-m", "handoff")
        sha_bad = _git(repo_bad, "rev-parse", "HEAD").strip()

        src_bad = (
            repo_bad
            / ".aw"
            / "records"
            / "backlog"
            / "open"
            / f"20261204-artifact-ids-01-{ID10_BACKLOG}-item.md"
        )
        dst_bad = (
            repo_bad
            / ".aw"
            / "records"
            / "backlog"
            / "graduated"
            / f"20261204-artifact-ids-01-{ID10_BACKLOG}-item.md"
        )
        dst_bad.parent.mkdir(parents=True, exist_ok=True)
        src_bad.replace(dst_bad)
        dst_bad.write_text(
            dst_bad.read_text(encoding="utf-8").replace(
                "status: open", "status: graduated", 1
            ),
            encoding="utf-8",
        )
        res_bad = artifact_meta.append(
            ID10_BACKLOG,
            [
                {
                    "op": "transition",
                    "from": "open",
                    "to": "graduated",
                    "path": f"backlog/graduated/20261204-artifact-ids-01-{ID10_BACKLOG}-item.md",
                    "message": "done ok",
                },
            ],
            project_context=check_engine._git_read_at_context(repo_bad),
        )
        assert res_bad.get("committed"), res_bad
        _git(repo_bad, "add", "-A")
        _git(repo_bad, "commit", "-q", "-m", "bad graduate")
        findings_bad = production_checks.backlog_graduate_legitimacy(
            repo_bad,
            ID10_BACKLOG,
            handoff_commit=sha_bad,
            status_before="open",
        )
        assert len(findings_bad) == 1
        assert findings_bad[0][0] == "BACKLOG-GRADUATE-LEGITIMACY"

        # 4. Same-append graduated_to field naming id10 passes even with generic message
        repo_gt = _make_v2_repo(tmp_path, monkeypatch, name="repo_gt", with_git=True)
        _create_record(
            repo_gt,
            artifact_id=ID10_BACKLOG,
            record_type="backlog",
            dest_rel=f"backlog/open/20261204-artifact-ids-01-{ID10_BACKLOG}-item.md",
            fields={
                "status": "open",
                "set": "artifact-ids",
                "priority": "high",
                "work_kind": "feature",
                "summary": "Graduate via graduated_to field",
            },
            body="# Backlog\n",
        )
        _git(repo_gt, "add", ".aw/records")
        _git(repo_gt, "commit", "-q", "-m", "handoff")
        sha_gt = _git(repo_gt, "rev-parse", "HEAD").strip()

        src_gt = (
            repo_gt
            / ".aw"
            / "records"
            / "backlog"
            / "open"
            / f"20261204-artifact-ids-01-{ID10_BACKLOG}-item.md"
        )
        dst_gt = (
            repo_gt
            / ".aw"
            / "records"
            / "backlog"
            / "graduated"
            / f"20261204-artifact-ids-01-{ID10_BACKLOG}-item.md"
        )
        dst_gt.parent.mkdir(parents=True, exist_ok=True)
        src_gt.replace(dst_gt)
        dst_gt.write_text(
            dst_gt.read_text(encoding="utf-8").replace(
                "status: open", "status: graduated", 1
            ),
            encoding="utf-8",
        )
        res_gt = artifact_meta.append(
            ID10_BACKLOG,
            [
                {
                    "op": "transition",
                    "from": "open",
                    "to": "graduated",
                    "path": f"backlog/graduated/20261204-artifact-ids-01-{ID10_BACKLOG}-item.md",
                    "message": "ok",
                },
                {
                    "op": "set",
                    "fields": {"graduated_to": ID10_PRIMARY},
                    "message": "ok",
                },
            ],
            project_context=check_engine._git_read_at_context(repo_gt),
        )
        assert res_gt.get("committed"), res_gt
        _git(repo_gt, "add", "-A")
        _git(repo_gt, "commit", "-q", "-m", "graduate via field")
        assert (
            production_checks.backlog_graduate_legitimacy(
                repo_gt,
                ID10_BACKLOG,
                handoff_commit=sha_gt,
                status_before="open",
            )
            == []
        )

        # 5. Legacy markdown history line branch (line 1701) naming only id10
        monkeypatch.setattr(
            production_checks._am,
            "history",
            lambda _id, project_context=None: [
                {"line": f"- 2026-12-04 graduated (bot): to {ID10_PRIMARY}"}
            ],
        )
        assert (
            production_checks.backlog_graduate_legitimacy(
                repo_gt,
                ID10_BACKLOG,
                handoff_commit=sha_gt,
                status_before="open",
            )
            == []
        )
        m_id10 = production_checks._GRADUATE_REF_RE.search(f"to {ID10_PRIMARY}")
        assert m_id10 is not None and m_id10.group(0) == ID10_PRIMARY
        assert production_checks._GRADUATE_REF_RE.search("done ok") is None

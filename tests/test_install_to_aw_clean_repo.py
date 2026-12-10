"""End-to-end behavioral regression tests for clean 2.0.0 `aw install --to-aw` migration.

Covers backlog item `28tug-tir65` Acceptance Criteria 5 through 8 and the post-migration
attention health gate across clean, schema-1 pending, offline-migrated, and violating
repositories without invoking any external LLM host.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
from pathlib import Path
from typing import Dict, Tuple

import pytest

from agent_workflows import cli, doctor
from agent_workflows.artifact_core import Drift
from agent_workflows.migrations import chain
from tests.record_builder import RecordBuilder
from tools.migrations import m0001_describe

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = REPO_ROOT / ".aw" / "system" / "workflows" / "templates"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_git_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    for git_args in (
        ["init", "-q", "-b", "main"],
        ["config", "user.email", "test@example.com"],
        ["config", "user.name", "Test User"],
        ["config", "commit.gpgsign", "false"],
        ["config", "core.autocrlf", "false"],
    ):
        _git(repo, *git_args)


def _run_cli(
    repo: Path, argv: list[str], *, aw_home: Path, monkeypatch: pytest.MonkeyPatch
) -> Tuple[int, str, str]:
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("AW_NONINTERACTIVE", "1")
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    old_cwd = Path.cwd()
    os.chdir(repo)
    try:
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 1
    finally:
        os.chdir(old_cwd)
    return int(rc), out_buf.getvalue(), err_buf.getvalue()


def _seed_legacy_agents_fixture(
    repo: Path,
    *,
    include_legacy_plans: bool = True,
    extra_files: Dict[str, str] | None = None,
) -> None:
    _init_git_repo(repo)
    seeded: Dict[str, str] = {
        ".agents/workflows/VERSION": "1.2.1\n",
        ".agents/workflows/index.md": "# Workflows\n",
        ".agents/README.md": (TEMPLATES_DIR / "agents-legacy-README.md").read_text(
            encoding="utf-8"
        ),
        ".agents/docs/README.md": (TEMPLATES_DIR / "agents-docs-README.md").read_text(
            encoding="utf-8"
        ),
        ".agents/plans/README.md": (TEMPLATES_DIR / "plans-README.md").read_text(
            encoding="utf-8"
        ),
        ".agents/skills/assess/SKILL.md": "# Assess skill\n",
    }
    if include_legacy_plans:
        seeded.update(
            {
                ".agents/plans/executed/20260701-0900-01-missing-status.md": (
                    "# IPD: Pre-cutover executed plan without status\n\n"
                    "## Goal\nHistorical executed plan with no Status bullet.\n"
                ),
                ".agents/plans/executed/20260702-0900-01-yaml-status.md": (
                    "---\nStatus: executed\n---\n\n"
                    "# IPD: Pre-cutover executed plan with YAML status\n\n"
                    "## Goal\nHistorical executed plan with YAML frontmatter Status.\n"
                ),
                ".agents/plans/executed/20260703-0900-01-implemented-status.md": (
                    "# IPD: Pre-cutover executed plan with legacy implemented status\n\n"
                    "- Status: implemented (2026-07-01)\n\n"
                    "## Goal\nHistorical executed plan with legacy implemented wording.\n"
                ),
                ".agents/plans/superseded/20260704-0900-01-stale-draft.md": (
                    "# IPD: Pre-cutover superseded plan with stale draft status\n\n"
                    "- Status: draft\n\n"
                    "## Goal\nRetired plan whose status stayed draft when moved to superseded.\n"
                ),
            }
        )
    if extra_files:
        seeded.update(extra_files)
    for rel, content in seeded.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "seed realistic legacy .agents fixture")


def _install_title_fallback_describer(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force default m0001 Describer to offline title fallback so no LLM host is called."""
    orig_init = m0001_describe.Describer.__init__

    def _offline_init(self, *args, **kwargs):
        kwargs["fallback"] = "title"
        orig_init(self, *args, **kwargs)

    monkeypatch.setattr(m0001_describe.Describer, "__init__", _offline_init)


def test_install_to_aw_clean_repo_end_to_end_with_legacy_plans_and_m0001(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Acceptance Criterion 8: realistic legacy `.agents/` fixture migrates cleanly, runs health gate, migrates metadata offline, and passes `aw attention --check`."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "legacy_full_fixture"
    _seed_legacy_agents_fixture(repo, include_legacy_plans=True)

    # (a)-(f) aw install --to-aw --yes without --migrate
    rc, stdout, stderr = _run_cli(
        repo,
        ["install", str(repo), "--to-aw", "--yes"],
        aw_home=aw_home,
        monkeypatch=monkeypatch,
    )
    assert rc == 0, f"STDOUT:\n{stdout}\nSTDERR:\n{stderr}"
    assert "Changes committed:" in stdout, stdout
    assert "dangling reference" not in (stdout + stderr).lower(), stdout + stderr
    assert doctor.probe_installed_doc_references(repo) == []

    # (a) Clean git working tree: zero untracked .aw/.gitignore or .aw/config/config.json
    porcelain = _git(repo, "status", "--porcelain").stdout.strip()
    assert porcelain == "", f"expected clean git status, got:\n{porcelain}"
    assert (repo / ".aw" / ".gitignore").is_file()
    assert not (repo / ".aw" / "config" / "config.json").exists()

    # (b) No uninventoried .aw/records/docs/ directory
    assert not (repo / ".aw" / "records" / "docs").exists()
    assert (repo / ".agents" / "skills" / "assess" / "SKILL.md").is_file()

    # (f) Health gate warned that schema-1 records need aw migrate metadata first
    assert "aw migrate metadata" in stdout, stdout
    assert "aw attention --check" in stdout, stdout

    # (d) aw migrate-layout status reports closed transaction
    rc_st, out_st, err_st = _run_cli(
        repo, ["migrate-layout", "status"], aw_home=aw_home, monkeypatch=monkeypatch
    )
    assert rc_st == 0, err_st or out_st
    assert "Active Transaction: False" in out_st, out_st
    assert "completed" in out_st and "Status:" in out_st, out_st
    assert "switched" in out_st and "Authority:" in out_st, out_st

    # (e) aw migrate --dry-run reports no pending layout migration
    rc_dry, out_dry, err_dry = _run_cli(
        repo,
        ["migrate", "--dry-run", "--json"],
        aw_home=aw_home,
        monkeypatch=monkeypatch,
    )
    assert rc_dry == 0, err_dry or out_dry
    dry_payload = json.loads(out_dry)
    pending_steps = [s.get("step") for s in dry_payload.get("steps", [])]
    assert "layout" not in pending_steps, dry_payload

    # (g) Run offline metadata migration, then verify `aw attention --check` exits 0 with valid: true
    rc_m, out_m, err_m = _run_cli(
        repo,
        ["migrate", "metadata", "--describe-fallback", "title"],
        aw_home=aw_home,
        monkeypatch=monkeypatch,
    )
    assert rc_m == 0, f"STDOUT:\n{out_m}\nSTDERR:\n{err_m}"
    assert chain.read_metadata_schema(repo) == 2

    rc_chk, out_chk, err_chk = _run_cli(
        repo,
        ["attention", "--check", "--dir", str(repo)],
        aw_home=aw_home,
        monkeypatch=monkeypatch,
    )
    assert rc_chk == 0, f"STDOUT:\n{out_chk}\nSTDERR:\n{err_chk}"

    rc_att, out_att, err_att = _run_cli(
        repo,
        ["attention", "--dir", str(repo), "--format", "json"],
        aw_home=aw_home,
        monkeypatch=monkeypatch,
    )
    assert rc_att == 0, f"STDOUT:\n{out_att}\nSTDERR:\n{err_att}"
    att_payload = json.loads(out_att)
    assert att_payload["valid"] is True, att_payload
    assert att_payload["violations"] == [], att_payload
    assert len(att_payload["items"]) == 4, att_payload

    superseded_items = [
        it for it in att_payload["items"] if "stale-draft" in it["path"]
    ]
    assert len(superseded_items) == 1, att_payload
    assert superseded_items[0]["native_status"] == "superseded"
    assert superseded_items[0]["attention_class"] == "parked"
    assert superseded_items[0]["attention_class"] != "ready"
    assert all(
        it["attention_class"] in ("done", "parked") for it in att_payload["items"]
    )


def test_install_to_aw_health_gate_passes_on_clean_and_offline_migrated_fixtures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Post-migration health gate confirms `valid: true` on both a legacy-records-free fixture and a full fixture migrated offline via `--migrate`."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()

    # 1. Legacy-records-free .agents/ fixture -> stamped schema 2 during install -> health gate passes immediately
    empty_repo = tmp_path / "legacy_no_records"
    _seed_legacy_agents_fixture(empty_repo, include_legacy_plans=False)
    rc1, out1, err1 = _run_cli(
        empty_repo,
        ["install", str(empty_repo), "--to-aw", "--yes"],
        aw_home=aw_home,
        monkeypatch=monkeypatch,
    )
    assert rc1 == 0, f"STDOUT:\n{out1}\nSTDERR:\n{err1}"
    assert (
        "post-migration attention check passed (valid: true, 0 item(s))." in out1
    ), out1
    assert _git(empty_repo, "status", "--porcelain").stdout.strip() == ""

    # 2. Full fixture with --migrate and offline title-fallback describer -> m0001 completes and health gate passes
    _install_title_fallback_describer(monkeypatch)
    full_repo = tmp_path / "legacy_with_migrate"
    _seed_legacy_agents_fixture(full_repo, include_legacy_plans=True)
    rc2, out2, err2 = _run_cli(
        full_repo,
        ["install", str(full_repo), "--to-aw", "--yes", "--migrate"],
        aw_home=aw_home,
        monkeypatch=monkeypatch,
    )
    assert rc2 == 0, f"STDOUT:\n{out2}\nSTDERR:\n{err2}"
    assert (
        "post-migration attention check passed (valid: true, 4 item(s))." in out2
    ), out2


def test_install_to_aw_health_gate_prints_per_rule_remediation_commands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Post-migration health gate warns non-fatally and prints deterministic per-rule remediation commands."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()

    # 1. End-to-end: legacy repo with a post-cutover executed plan carrying legacy 'implemented' status -> health gate lists remediation and exits 0
    _install_title_fallback_describer(monkeypatch)
    viol_repo = tmp_path / "legacy_post_cutover_violation"
    _seed_legacy_agents_fixture(
        viol_repo,
        include_legacy_plans=False,
        extra_files={
            ".agents/plans/executed/20990115-0900-01-post-unknown.md": (
                "# IPD: Post-cutover executed plan with legacy status\n\n"
                "- Status: implemented (2099-01-15)\n\n"
                "## Goal\nPost-cutover plan that must still fail strict status check.\n"
            ),
        },
    )
    rc, stdout, stderr = _run_cli(
        viol_repo,
        ["install", str(viol_repo), "--to-aw", "--yes", "--migrate"],
        aw_home=aw_home,
        monkeypatch=monkeypatch,
    )
    assert rc == 0, f"STDOUT:\n{stdout}\nSTDERR:\n{stderr}"
    assert "post-migration attention check found" in stdout, stdout
    assert "attention.unknown-status" in stdout, stdout
    assert "aw ipd set <status>" in stdout, stdout

    # 2. All rule-to-remediation mappings verified directly against real scan violations (specs, backlog, uninventoried tree, fallback)
    board_repo = tmp_path / "board_violations"
    _init_git_repo(board_repo)
    chain.write_metadata_schema(board_repo, 2)
    rb = RecordBuilder(board_repo)
    rb.spec(
        id6="spg001",
        title="Deferred without gate",
        when="2026-11-10",
        set="gset",
        order=1,
        slug="def-nogate",
        status="deferred",
        author="t",
        history=["- 2026-11-10 deferred (t): deferred."],
        body="## Body\n\nNo gate recorded.\n",
    )
    rb.backlog(
        id6="bkg001",
        title="Blocked without gate",
        when="2026-11-10",
        set="gset",
        order=2,
        slug="blk-nogate",
        status="blocked",
        priority="medium",
        work_kind="bug",
        history=["- 2026-11-10 blocked (t): blocked."],
        body="## Body\n\nNo gate recorded.\n",
    )
    rb.plan(
        id6="pld001",
        title="Conflicting executed plan",
        when="2026-11-10",
        set="gset",
        order=3,
        slug="conf-exec",
        status="superseded",
        disposition="executed",
        history=["- 2026-11-10 superseded (t): superseded."],
    )
    uninv = board_repo / ".aw" / "records" / "scratch-notes" / "note.md"
    uninv.parent.mkdir(parents=True, exist_ok=True)
    uninv.write_text("# Stray note\n", encoding="utf-8")

    stream = io.StringIO()
    term = cli.Term(color=False, stream=stream)
    cli._run_post_migration_attention_health_gate(board_repo, term)
    gate_out = stream.getvalue()

    assert "attention.uninventoried-tree" in gate_out, gate_out
    assert "aw adopt" in gate_out and "aw attention --check" in gate_out, gate_out
    assert "attention.gate-missing" in gate_out, gate_out
    assert (
        "aw specs set deferred spg001 --gate-kind <kind> --gate-ref <ref>" in gate_out
    ), gate_out
    assert "attention.disposition-mismatch" in gate_out, gate_out
    assert "aw ipd set <status> pld001" in gate_out, gate_out

    # Direct per-rule remediation checks for backlog.gate-missing, spec/backlog status rules, and fallback
    assert (
        cli._remediation_for_attention_drift(
            Drift(
                ".aw/records/backlog/blocked/20261110-gset-02-bkg001-blk-nogate.backlog.md",
                "backlog.gate-missing",
                "blocked item requires - Gate-Kind: and - Gate-Ref:",
            )
        )
        == "aw backlog set blocked bkg001 --gate-kind <kind> --gate-ref <ref>"
    )
    assert (
        cli._remediation_for_attention_drift(
            Drift(
                ".aw/records/specs/draft/20261110-gset-01-spg001-def-nogate.spec.md",
                "attention.missing-status",
                "no spec Status",
            )
        )
        == "aw specs set <status> spg001 (or `aw meta repair spg001`)"
    )
    assert (
        cli._remediation_for_attention_drift(
            Drift(
                ".aw/records/backlog/open/20261110-gset-02-bkg001-blk-nogate.backlog.md",
                "attention.unknown-status",
                "backlog status 'bogus'",
            )
        )
        == "aw backlog set <status> bkg001 (or `aw meta repair bkg001`)"
    )
    assert (
        cli._remediation_for_attention_drift(
            Drift(".aw/records/other/file.md", "attention.some-future-rule", "detail")
        )
        == "aw attention --check"
    )

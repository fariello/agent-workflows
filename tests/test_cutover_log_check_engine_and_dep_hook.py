"""Core behavioral tests for post-cutover check_engine log readers and dep-gate hook (74pec-xej28).

Covers backlog items:
- ``75zew-zex31``: ``check_collisions`` and ``check_name_identity`` reading log-backed id/set and
  YAML-mirror ids without creating untracked ``.aw/state/index.db``.
- ``32tin-qin54``: ``_plan_date_compact``, ``carrier_severity_for_plan``, ``evaluate_durable_carrier``,
  ``_is_grandfathered_plan``, and ``check_ipd_lint_reach`` resolving log-format plan dates.
- ``13caz-dor69``: ``_evaluate_ipd_dependencies_impl`` consulting ``state_map`` when ``plans`` is
  supplied (including ``ipd_lint.lint_file`` and companion-repo sibling dependencies).
- ``64cum-kef90``: ``hooks/ipd_dependency_statement_gate.py`` failing closed with a deduplicated
  ``check.ipd-dependency-malformed`` refusal on corrupt staged IPD/meta logs while allowing
  valid staged IPDs and unrelated non-IPD staged files.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

import pytest

from agent_workflows import (
    artifact_meta as meta,
    check_engine,
    ipd_lint,
    ipd_schema,
)
from agent_workflows.hooks import ipd_dependency_statement_gate as dep_gate

pytestmark = pytest.mark.core


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, f"git {' '.join(args)} failed: {proc.stderr}"
    return proc


def _init_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str = "repo",
    git: bool = True,
    schema: Optional[int] = 2,
    extra_config: Optional[Dict[str, Any]] = None,
) -> Path:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    repo = tmp_path / name
    for sub in (
        "meta",
        "plans/pending",
        "plans/executed",
        "specs/draft",
        "specs/approved",
        "backlog/open",
        "research",
        "reviews",
    ):
        (repo / ".aw" / "records" / sub).mkdir(parents=True, exist_ok=True)
    if schema is not None or extra_config:
        cfg_dir = repo / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        cfg: Dict[str, Any] = {}
        if schema is not None:
            cfg["metadata_schema"] = schema
        if extra_config:
            cfg.update(extra_config)
        (cfg_dir / "project.json").write_text(
            json.dumps(cfg, indent=2) + "\n", encoding="utf-8"
        )
    if git:
        _git(repo, "init", "-b", "main", "-q")
        _git(repo, "config", "user.name", "Test User")
        _git(repo, "config", "user.email", "test@example.com")
        _git(repo, "config", "commit.gpgsign", "false")
        (repo / ".gitignore").write_text(
            ".aw/state/\n.aw/worktrees/\n.aw/runs/\n", encoding="utf-8"
        )
        (repo / "README.md").write_text("fixture\n", encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "init")
    return repo


def _minimal_plan_body(
    title: str = "Sample Plan",
    *,
    extra_sections: str = "",
) -> str:
    return (
        f"# IPD: {title}\n\n"
        "## Goal\n\n"
        "Deliver the sample change cleanly.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 Perform sample change.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: sample change complete.\n"
        "  - Execution state: pending\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: paste sample check output.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n"
        f"{extra_sections}"
    )


def _create_log_plan(
    repo: Path,
    *,
    id6: str,
    rel_dest: str,
    status: str = "draft",
    set_val: str = "demo",
    order: int = 1,
    item_dependencies: Optional[str] = "none",
    body: Optional[str] = None,
    created_at: Optional[str] = None,
    extra_fields: Optional[Dict[str, Any]] = None,
    ctx: Optional[Any] = None,
) -> Path:
    use_ctx = ctx or meta.legacy_context(repo)
    fields: Dict[str, Any] = {
        "title": f"Plan {id6}",
        "plan_role": "child",
        "status": status,
        "set": set_val,
        "order": order,
        "scope_paths": ["x.py"],
        "priority": "medium",
        "work_kind": "bug",
    }
    if item_dependencies is not None:
        fields["item_dependencies"] = item_dependencies
    if extra_fields:
        fields.update(extra_fields)
    meta.create(
        id6,
        "ipd",
        fields,
        body if body is not None else _minimal_plan_body(f"Plan {id6}"),
        destination=rel_dest,
        project_context=use_ctx,
    )
    records_root = Path(use_ctx.logical_roots["records"])
    if created_at is not None:
        log_path = records_root / "meta" / f"{id6}.jsonl"
        lines = [
            ln
            for ln in log_path.read_text(encoding="utf-8").splitlines(keepends=True)
            if ln.strip()
        ]
        rewritten = []
        for ln in lines:
            ev = meta.decode_line(ln)
            ev["at"] = created_at
            rewritten.append(meta.encode_event(ev))
        log_path.write_text("".join(rewritten), encoding="utf-8")
        index_db = Path(use_ctx.logical_roots["state"]) / "index.db"
        if index_db.exists():
            index_db.unlink()
    return records_root / rel_dest


# --------------------------------------------------------------------------------------
# 1. Backlog 75zew-zex31: check_collisions and check_name_identity on log-format records
# --------------------------------------------------------------------------------------


def test_check_collisions_detects_duplicate_yaml_mirror_id_and_log_setid_conflict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, monkeypatch, git=False)
    ctx = meta.legacy_context(repo)

    # First file owns meta/dup111.jsonl; second file carries a duplicate YAML-mirror `id: dup111`
    # with no second log path entry in meta/dup111.jsonl.
    _create_log_plan(
        repo,
        id6="dup111",
        rel_dest="plans/pending/20261127-demo-01-dup111-first.ipd.md",
        status="approved",
        set_val="demo (Alpha)",
        order=1,
        ctx=ctx,
    )
    second_spec = (
        repo
        / ".aw"
        / "records"
        / "specs"
        / "draft"
        / "20261127-demo-01-dup111-second.spec.md"
    )
    second_spec.write_text(
        meta.render_in_file_mirror("dup111", "spec", "draft") + "# Spec: Duplicate\n",
        encoding="utf-8",
    )

    # Two log-format plans sharing setid `topic` with conflicting descriptives in meta logs only.
    _create_log_plan(
        repo,
        id6="set111",
        rel_dest="plans/pending/20261127-topic-01-set111-a.ipd.md",
        status="approved",
        set_val="topic (First Name)",
        order=1,
        ctx=ctx,
    )
    _create_log_plan(
        repo,
        id6="set222",
        rel_dest="plans/pending/20261127-topic-02-set222-b.ipd.md",
        status="approved",
        set_val="topic (Second Name)",
        order=2,
        ctx=ctx,
    )

    # Legacy non-log multi-key YAML research record must remain unflagged for YAML `id:`.
    legacy_research = (
        repo
        / ".aw"
        / "records"
        / "research"
        / "20260801-1200-01-legacy-note.research.md"
    )
    legacy_research.write_text(
        "---\nid: dup111\ntitle: Legacy YAML Research\ndate: 2026-08-01\n---\n\nBody.\n",
        encoding="utf-8",
    )

    # Remove .aw/state so we prove check_collisions creates no untracked index.db.
    state_dir = repo / ".aw" / "state"
    if state_dir.exists():
        shutil.rmtree(state_dir)

    drift = check_engine.check_collisions(repo)
    assert not (state_dir / "index.db").exists()

    id_collisions = [d for d in drift if d.rule == "check.id6-collision"]
    assert len(id_collisions) == 1, drift
    assert "dup111" in id_collisions[0].detail
    assert "20261127-demo-01-dup111-second.spec.md" in id_collisions[0].location

    set_collisions = [d for d in drift if d.rule == "check.setid-collision"]
    assert len(set_collisions) == 1, drift
    assert "topic" in set_collisions[0].detail
    assert "First Name" in set_collisions[0].detail
    assert "Second Name" in set_collisions[0].detail


def test_check_name_identity_detects_log_setid_drift_without_body_quote_false_positives(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, monkeypatch, git=False)
    ctx = meta.legacy_context(repo)

    # Filename carries `demo`, while meta/<id6>.jsonl declares `set: topic (Topic Desc)`.
    drifted = _create_log_plan(
        repo,
        id6="drf111",
        rel_dest="plans/pending/20261127-demo-01-drf111-drifted.ipd.md",
        status="approved",
        set_val="topic (Topic Desc)",
        order=1,
        ctx=ctx,
    )

    # Clean log-format plan whose filename matches `set: clean` but whose body quotes `- Set: bogus`.
    _create_log_plan(
        repo,
        id6="cln222",
        rel_dest="plans/pending/20261127-clean-01-cln222-quoted.ipd.md",
        status="approved",
        set_val="clean (Clean Desc)",
        order=1,
        body=_minimal_plan_body("Quoted Example")
        + "\nExample line in body:\n- Set: bogus\n- Id: zzz999\n",
        ctx=ctx,
    )

    state_dir = repo / ".aw" / "state"
    if state_dir.exists():
        shutil.rmtree(state_dir)

    drift = check_engine.check_name_identity(repo)
    assert not (state_dir / "index.db").exists()

    assert [d.rule for d in drift] == ["check.identity-absent-from-name"]
    assert Path(drift[0].location).resolve() == drifted.resolve()
    assert "[drift]" in drift[0].detail
    assert "Set: topic" in drift[0].detail


# --------------------------------------------------------------------------------------
# 2. Backlog 32tin-qin54: log-format plan date resolution across check_engine readers
# --------------------------------------------------------------------------------------


def test_plan_date_helpers_carrier_severity_grandfather_and_ipd_lint_reach_on_log_plans(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(
        tmp_path,
        monkeypatch,
        git=False,
        extra_config={"cutovers": {"carrier_obligations": "2026-09-19"}},
    )
    ctx = meta.legacy_context(repo)

    # Post-cutover log-format plan with an uncarried obligation (no `- Date:` bullet in markdown).
    uncarried_body = _minimal_plan_body(
        "Uncarried Log Plan",
        extra_sections="\n## Deferred / out of scope (with reason)\n\n- Follow-up item with no carrier.\n",
    )
    post_plan = _create_log_plan(
        repo,
        id6="car111",
        rel_dest="plans/pending/20261127-demo-01-car111-uncarried.ipd.md",
        status="approved",
        set_val="demo",
        order=1,
        body=uncarried_body,
        created_at="2026-11-27T12:00:00Z",
        ctx=ctx,
    )
    post_text = post_plan.read_text(encoding="utf-8")
    post_state = meta.read("car111", project_context=ctx)

    # Single-arg text-only call stays None (does not mask filename-vs-body date mismatch checks),
    # while state/path-aware call resolves compact YYYYMMDD from the log state.
    assert check_engine._plan_date_compact(post_text) is None
    assert (
        check_engine._plan_date_compact(post_text, state=post_state, path=post_plan)
        == "20261127"
    )
    assert (
        check_engine.carrier_severity_for_plan(
            post_text, repo_root=repo, plan_path=post_plan
        )
        == "error"
    )
    assert (
        check_engine._is_grandfathered_plan(
            post_text, "2026-09-19", state=post_state, path=post_plan
        )
        is False
    )

    carrier_drift = check_engine.evaluate_durable_carrier(
        repo, plan_path=post_plan, plan_text=post_text
    )
    assert len(carrier_drift) == 1
    assert carrier_drift[0].rule == "check.ipd-uncarried-obligation"
    assert carrier_drift[0].severity == "error"

    # Pre-cutover log-format plan stays grandfathered (`info` severity and `_is_grandfathered_plan=True`).
    pre_plan = _create_log_plan(
        repo,
        id6="pre111",
        rel_dest="plans/pending/20260801-demo-02-pre111-legacy.ipd.md",
        status="approved",
        set_val="demo",
        order=2,
        body=uncarried_body,
        created_at="2026-08-01T12:00:00Z",
        ctx=ctx,
    )
    pre_text = pre_plan.read_text(encoding="utf-8")
    pre_state = meta.read("pre111", project_context=ctx)
    assert (
        check_engine.carrier_severity_for_plan(
            pre_text, repo_root=repo, plan_path=pre_plan
        )
        == "info"
    )
    assert (
        check_engine._is_grandfathered_plan(
            pre_text, "2026-09-19", state=pre_state, path=pre_plan
        )
        is True
    )

    # Terminal-directory log-format plans for check_ipd_lint_reach IPD-M105 parity:
    # (1) post-cutover offender (`to-review` sitting in `executed/`) -> MUST report IPD-M105;
    # (2) pre-cutover terminal plan -> suppressed by M105 cutover;
    # (3) post-cutover matching `executed` plan -> clean.
    offender = _create_log_plan(
        repo,
        id6="trm111",
        rel_dest="plans/executed/20261127-demo-03-trm111-bad-terminal.ipd.md",
        status="to-review",
        set_val="demo",
        order=3,
        created_at="2026-11-27T12:00:00Z",
        ctx=ctx,
    )
    pre_term = _create_log_plan(
        repo,
        id6="trm222",
        rel_dest="plans/executed/20260701-demo-04-trm222-old-terminal.ipd.md",
        status="to-review",
        set_val="demo",
        order=4,
        created_at="2026-07-01T12:00:00Z",
        ctx=ctx,
    )
    clean_term = _create_log_plan(
        repo,
        id6="trm333",
        rel_dest="plans/executed/20261127-demo-05-trm333-good-terminal.ipd.md",
        status="executed",
        set_val="demo",
        order=5,
        created_at="2026-11-27T12:00:00Z",
        ctx=ctx,
    )

    state_dir = repo / ".aw" / "state"
    if state_dir.exists():
        shutil.rmtree(state_dir)

    reach_drift = check_engine.check_ipd_lint_reach(repo)
    assert not (state_dir / "index.db").exists()

    terminal_findings = [
        d for d in reach_drift if "plans/executed/" in d.location.replace("\\", "/")
    ]
    assert len(terminal_findings) == 1, terminal_findings
    assert terminal_findings[0].rule == "check.ipd-lint-diagnostic"
    assert "IPD-M105" in terminal_findings[0].detail
    assert Path(terminal_findings[0].location).resolve() == offender.resolve()

    # Cross-surface agreement with ipd_lint.lint_file on the three terminal files.
    lint_error_paths = {
        p.resolve()
        for p in (offender, pre_term, clean_term)
        if ipd_lint.lint_file(p).disposition == "error"
    }
    assert lint_error_paths == {offender.resolve()}


# --------------------------------------------------------------------------------------
# 3. Backlog 13caz-dor69: evaluate_ipd_dependencies with plans=[(path, text)] & ipd_lint
# --------------------------------------------------------------------------------------


def test_ipd_lint_and_evaluate_ipd_dependencies_read_log_deps_when_plans_passed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(
        tmp_path,
        monkeypatch,
        git=False,
        extra_config={"cutovers": {"dependency_schema": "2026-08-25"}},
    )
    ctx = meta.legacy_context(repo)

    # Sibling plan that exists so a valid dependency resolves cleanly.
    _create_log_plan(
        repo,
        id6="sib111",
        rel_dest="plans/pending/20261127-demo-01-sib111-sibling.ipd.md",
        status="approved",
        set_val="demo",
        order=1,
        item_dependencies="none",
        ctx=ctx,
    )
    valid_plan = _create_log_plan(
        repo,
        id6="val222",
        rel_dest="plans/pending/20261127-demo-02-val222-valid-dep.ipd.md",
        status="to-review",
        set_val="demo",
        order=2,
        item_dependencies="executed:sib111",
        ctx=ctx,
    )
    dangling_plan = _create_log_plan(
        repo,
        id6="dng333",
        rel_dest="plans/pending/20261127-demo-03-dng333-dangling-dep.ipd.md",
        status="to-review",
        set_val="demo",
        order=3,
        item_dependencies="executed:zzzzzz",
        ctx=ctx,
    )
    # Self-edge in JSONL log: valid syntax at replay, malformed self-dependency in check_engine.
    self_edge_plan = _create_log_plan(
        repo,
        id6="slf444",
        rel_dest="plans/pending/20261127-demo-04-slf444-self-dep.ipd.md",
        status="to-review",
        set_val="demo",
        order=4,
        item_dependencies="executed:slf444",
        ctx=ctx,
    )
    # Post-cutover log-format plan with NO item_dependencies (must NOT be silently grandfathered).
    missing_dep_plan = _create_log_plan(
        repo,
        id6="mis555",
        rel_dest="plans/pending/20261127-demo-05-mis555-missing-dep.ipd.md",
        status="to-review",
        set_val="demo",
        order=5,
        item_dependencies=None,
        ctx=ctx,
    )

    # 1. ipd_lint.lint_file at a dependency-blocking checkpoint passes plans=[(path, text)].
    valid_res = ipd_lint.lint_file(valid_plan, checkpoint="review-finalize")
    assert all(
        d.code != ipd_schema.RULE_IPD_DEP_DANGLING for d in valid_res.diagnostics
    ), valid_res.diagnostics

    dangling_res = ipd_lint.lint_file(dangling_plan, checkpoint="review-finalize")
    assert any(
        d.code == ipd_schema.RULE_IPD_DEP_DANGLING for d in dangling_res.diagnostics
    ), dangling_res.diagnostics

    # 2. Direct evaluate_ipd_dependencies(..., plans=[(path, text)]) reports both dangling and
    #    malformed findings from JSONL logs as well as inline legacy text overrides and missing deps.
    direct_dangling = check_engine.evaluate_ipd_dependencies(
        repo,
        phase="pre-execution",
        plans=[(dangling_plan, dangling_plan.read_text(encoding="utf-8"))],
    )
    assert [d.rule for d in direct_dangling] == [ipd_schema.RULE_IPD_DEP_DANGLING]
    assert "zzzzzz" in direct_dangling[0].detail

    direct_self_malformed = check_engine.evaluate_ipd_dependencies(
        repo,
        phase="pre-execution",
        plans=[(self_edge_plan, self_edge_plan.read_text(encoding="utf-8"))],
    )
    malformed_hits = [
        d for d in direct_self_malformed if d.rule == ipd_schema.RULE_IPD_DEP_MALFORMED
    ]
    assert len(malformed_hits) == 1, direct_self_malformed
    assert "slf444" in malformed_hits[0].detail

    inline_malformed_text = (
        "# IPD: Inline Malformed\n\n"
        "- Date: 2026-11-27\n"
        "- Status: to-review\n"
        "- Set: demo\n"
        "- Order: 6\n"
        "- Id: inl666\n"
        "- Item-Dependencies: not-a-valid-edge\n"
    )
    direct_inline_malformed = check_engine.evaluate_ipd_dependencies(
        repo,
        phase="pre-execution",
        plans=[(valid_plan, inline_malformed_text)],
    )
    assert [d.rule for d in direct_inline_malformed] == [
        ipd_schema.RULE_IPD_DEP_MALFORMED
    ]

    direct_missing = check_engine.evaluate_ipd_dependencies(
        repo,
        phase="pre-execution",
        plans=[(missing_dep_plan, missing_dep_plan.read_text(encoding="utf-8"))],
    )
    assert [d.rule for d in direct_missing] == [ipd_schema.RULE_IPD_DEP_MISSING]


def test_ipd_lint_resolves_companion_repo_log_sibling_dependency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    target = tmp_path / "target_repo"
    companion = tmp_path / "target_repo.aw"
    (target / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    for sub in ("meta", "plans/pending", "reviews"):
        (companion / "records" / sub).mkdir(parents=True, exist_ok=True)
    (target / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "delivery_mode": "clean-delta",
                "records_backend": "companion",
                "metadata_schema": 2,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    from agent_workflows import project_context

    ctx = project_context.resolve_project_context(target_repo=str(target))
    _create_log_plan(
        target,
        id6="cmp111",
        rel_dest="plans/pending/20261127-probe-01-cmp111-first.ipd.md",
        status="to-review",
        set_val="probe",
        order=1,
        item_dependencies="none",
        ctx=ctx,
    )
    plan2 = _create_log_plan(
        target,
        id6="cmp222",
        rel_dest="plans/pending/20261127-probe-02-cmp222-second.ipd.md",
        status="to-review",
        set_val="probe",
        order=2,
        item_dependencies="executed:cmp111",
        ctx=ctx,
    )
    res_ok = ipd_lint.lint_file(plan2, checkpoint="pre-execution")
    assert all(
        d.code != ipd_schema.RULE_IPD_DEP_DANGLING for d in res_ok.diagnostics
    ), res_ok.diagnostics

    meta.append(
        "cmp222",
        [{"op": "set", "fields": {"item_dependencies": "executed:zzzzzz"}}],
        project_context=ctx,
    )
    res_bad = ipd_lint.lint_file(plan2, checkpoint="pre-execution")
    assert any(
        d.code == ipd_schema.RULE_IPD_DEP_DANGLING for d in res_bad.diagnostics
    ), res_bad.diagnostics


# --------------------------------------------------------------------------------------
# 4. Backlog 64cum-kef90: ipd_dependency_statement_gate fail-closed on corrupt staged logs
# --------------------------------------------------------------------------------------


def _write_corrupt_ipd_log(
    repo: Path, id6: str, rel_md: str, dep_value: str
) -> tuple[Path, Path]:
    md_path = repo / ".aw" / "records" / rel_md
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(
        meta.render_in_file_mirror(id6, "ipd", "draft")
        + _minimal_plan_body(f"Corrupt {id6}"),
        encoding="utf-8",
    )
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    ev = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-11-27T12:00:00Z",
        "actor": {"tool": "aw test"},
        "op": "create",
        "path": rel_md,
        "fields": {
            "id": id6,
            "type": "ipd",
            "plan_role": "child",
            "status": "draft",
            "set": "demo",
            "order": 1,
            "item_dependencies": dep_value,
        },
    }
    log_path.write_text(meta.encode_event(ev), encoding="utf-8")
    return md_path, log_path


def test_dep_gate_refuses_corrupt_staged_meta_log_deduplicated_and_allows_valid_commits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, monkeypatch, git=True)
    ctx = meta.legacy_context(repo)

    # Case 1: Staging BOTH .ipd.md and corrupt meta/<id6>.jsonl (duplicate edge) produces exit 1
    # with ONE deduplicated check.ipd-dependency-malformed message.
    rel_md = "plans/pending/20261127-demo-01-cor111-corrupt.ipd.md"
    md_path, log_path = _write_corrupt_ipd_log(
        repo, "cor111", rel_md, "executed:cor111, executed:cor111"
    )
    _git(
        repo,
        "add",
        "--",
        str(md_path.relative_to(repo)),
        str(log_path.relative_to(repo)),
    )
    rc_both, msgs_both = dep_gate.check(repo)
    assert rc_both == 1
    assert len(msgs_both) == 1, msgs_both
    assert ipd_schema.RULE_IPD_DEP_MALFORMED in msgs_both[0]
    assert "cor111" in msgs_both[0]

    # Case 2: Staging ONLY corrupt meta/<id6>.jsonl (meta-log-only) also refuses with exit 1
    # and ONE check.ipd-dependency-malformed message.
    _git(repo, "reset", "-q", "HEAD", "--", str(md_path.relative_to(repo)))
    rc_log_only, msgs_log_only = dep_gate.check(repo)
    assert rc_log_only == 1
    assert len(msgs_log_only) == 1, msgs_log_only
    assert ipd_schema.RULE_IPD_DEP_MALFORMED in msgs_log_only[0]
    assert "cor111" in msgs_log_only[0]

    # Case 3: Staging completely unparseable JSON in meta/<id6>.jsonl cannot rule out an IPD
    # and fails closed with exit 1 + check.ipd-dependency-malformed.
    _git(repo, "reset", "-q")
    unparseable_log = repo / ".aw" / "records" / "meta" / "bad222.jsonl"
    unparseable_log.write_text("{not valid json\n", encoding="utf-8")
    _git(repo, "add", "--", str(unparseable_log.relative_to(repo)))
    rc_unp, msgs_unp = dep_gate.check(repo)
    assert rc_unp == 1
    assert len(msgs_unp) == 1, msgs_unp
    assert ipd_schema.RULE_IPD_DEP_MALFORMED in msgs_unp[0]
    assert "bad222.jsonl" in msgs_unp[0]

    # Case 4: Staging a corrupt non-IPD spec meta log or an unrelated file does not trigger IPD gate.
    _git(repo, "reset", "-q")
    spec_log = repo / ".aw" / "records" / "meta" / "spc333.jsonl"
    spec_log.write_text(
        meta.encode_event(
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-11-27T12:00:00Z",
                "actor": {"tool": "aw test"},
                "op": "create",
                "path": "specs/draft/20261127-demo-01-spc333-spec.spec.md",
                "fields": {"id": "spc333", "type": "spec", "status": "draft"},
            }
        )
        + "{broken second line\n",
        encoding="utf-8",
    )
    unrelated = repo / "notes.txt"
    unrelated.write_text("hello\n", encoding="utf-8")
    _git(
        repo,
        "add",
        "--",
        str(spec_log.relative_to(repo)),
        str(unrelated.relative_to(repo)),
    )
    rc_non_ipd, msgs_non_ipd = dep_gate.check(repo)
    assert rc_non_ipd == 0
    assert msgs_non_ipd == []

    # Case 5: Staging a valid log-format IPD with valid item_dependencies passes with exit 0, [].
    _git(repo, "reset", "-q")
    valid_md = _create_log_plan(
        repo,
        id6="ok0111",
        rel_dest="plans/pending/20261127-demo-02-ok0111-valid.ipd.md",
        status="draft",
        set_val="demo",
        order=2,
        item_dependencies="none",
        ctx=ctx,
    )
    valid_log = repo / ".aw" / "records" / "meta" / "ok0111.jsonl"
    _git(
        repo,
        "add",
        "--",
        str(valid_md.relative_to(repo)),
        str(valid_log.relative_to(repo)),
    )
    rc_ok, msgs_ok = dep_gate.check(repo)
    assert rc_ok == 0
    assert msgs_ok == []

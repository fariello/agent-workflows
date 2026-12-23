"""Behavioral tests for IPD 99xak-miq88 (Set retorphan, backlog 93cak-vah64).

Covers all six scenario groups without source-text inspection:
1. Dropped release gate on gate-only supersession (`check.superseded-plan-release-gate-dropped`).
2. Live successor via `--supersedes` (`aw ipd set` and `aw set`) with `blocks_release` inheritance.
3. Shipped (`executed`) successor, chained supersession, subsequent gate loss, and cycle termination.
4. Exemptions (`--blocks-release -`, `split_from`, `from_backlog`, `not-executed`), cutover gating,
   and `config.KNOWN_FEATURE_CUTOVERS` / `config.sync_cutovers_on_install`.
5. `--supersedes` CLI validation (`-` clear, explicit `--blocks-release -` override, existing gate
   preservation, self-supersession, unresolvable target, malformed ID, unsupported record type).
6. Live plan with `executed:<retired>` edge (`check.ipd-dependency-retired-target`) across
   `aw check plans`, `aw check all`, `aw ipd lint`, `runner_shared.preflight_dependency_findings`,
   and `hooks.ipd_dependency_statement_gate.check`.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    artifact_meta,
    check_engine,
    config,
    ipd_schema,
    runner_shared,
)
from agent_workflows.hooks import ipd_dependency_statement_gate as dep_hook
from tests.record_builder import RecordBuilder
from tests.support import clone_template_git_repo, run_cli_inproc


def _init_repo(
    tmp_path: Path,
    *,
    stamp_cutover: str | None = "2026-12-19",
    with_git: bool = False,
) -> tuple[Path, RecordBuilder]:
    repo = tmp_path / "repo"
    for sub in (
        ".aw/config",
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/plans/superseded",
        ".aw/records/plans/not-executed",
        ".aw/records/backlog/open",
        ".aw/records/releases",
        ".aw/records/meta",
    ):
        (repo / sub).mkdir(parents=True, exist_ok=True)
    cfg: dict[str, Any] = {
        "schema_version": 1,
        "records": {"backend": "in-tree"},
    }
    if stamp_cutover is not None:
        cfg["cutovers"] = {"retired_plan_gate": stamp_cutover}
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(cfg, indent=2) + "\n", encoding="utf-8"
    )
    if with_git:
        clone_template_git_repo(repo, with_commit=False, branch="main")
    rb = RecordBuilder(repo)
    rb.release(
        id6="rel001",
        version="1.0.0",
        status="planned",
        when="2026-12-01",
        summary="Next release",
    )
    return repo, rb


def _make_plan(
    rb: RecordBuilder,
    *,
    id6: str,
    status: str = "to-review",
    disposition: str | None = None,
    when: str = "2026-12-19",
    set_name: str = "demo",
    order: int = 1,
    slug: str | None = None,
    item_dependencies: str = "none",
    blocks_release: str | None = None,
    from_backlog: str | None = None,
    supersedes: str | None = None,
    split_from: str | None = None,
    readiness: str | None = None,
) -> Path:
    extra: dict[str, Any] = {}
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if supersedes is not None:
        extra["supersedes"] = supersedes
    if split_from is not None:
        extra["split_from"] = split_from
    if disposition is None:
        disposition = (
            status
            if status in ("executed", "superseded", "not-executed")
            else "pending"
        )
    out = rb.plan(
        id6=id6,
        title=f"Plan {id6}",
        status=status,
        disposition=disposition,
        when=when,
        set=set_name,
        order=order,
        slug=slug or f"plan-{id6}",
        scope_paths="agent_workflows/demo.py",
        item_dependencies=item_dependencies,
        readiness=readiness,
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _read_plan_state(repo: Path, id6: str) -> artifact_meta.State:
    ctx = check_engine._meta_context_for_repo(repo)
    with artifact_meta.ephemeral_if_uninitialized():
        return artifact_meta.read(id6, project_context=ctx)


def _rewrite_log_dates(repo: Path, id6: str, iso_day: str) -> None:
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    events = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    for ev in events:
        if ev.get("at"):
            ev["at"] = f"{iso_day}T00:00:00+00:00"
        if "observed_day" in ev:
            ev["observed_day"] = iso_day
    log_path.write_text(
        "".join(
            json.dumps(ev, sort_keys=True, separators=(",", ":")) + "\n"
            for ev in events
        ),
        encoding="utf-8",
    )
    idx_db = repo / ".aw" / "state" / "index.db"
    if idx_db.is_file():
        idx_db.unlink()


# --------------------------------------------------------------------------------------
# Scenario group 1: Dropped gate on gate-only supersession
# --------------------------------------------------------------------------------------


def test_superseded_gate_only_plan_flags_dropped_release_gate(tmp_path: Path) -> None:
    repo, rb = _init_repo(tmp_path, stamp_cutover="2026-12-19")
    _make_plan(rb, id6="10aaa1", status="to-review", blocks_release="next")

    spec = check_engine.rule_spec("check.superseded-plan-release-gate-dropped")
    assert spec.severity == "error"
    assert spec.invariant == "I-07"
    assert (
        "check.superseded-plan-release-gate-dropped" in check_engine.RELEASE_GATE_RULES
    )

    res_retire = run_cli_inproc(
        "ipd",
        "set",
        "superseded",
        "10aaa1",
        "-m",
        "replaced manually",
        "--no-commit",
        cwd=repo,
    )
    assert res_retire.returncode == 0, res_retire.stdout + res_retire.stderr

    for cmd in (
        ("check", "release-gates", "--json"),
        ("check", "all", "--json"),
    ):
        res = run_cli_inproc(*cmd, cwd=repo)
        assert res.returncode != 0, res.stdout + res.stderr
        payload = json.loads(res.stdout)
        diags = [
            d
            for d in (payload.get("diagnostics") or [])
            if d.get("rule") == "check.superseded-plan-release-gate-dropped"
        ]
        assert len(diags) == 1, payload
        assert "10aaa1" in diags[0]["detail"]
        assert "next" in diags[0]["detail"]


# --------------------------------------------------------------------------------------
# Scenario group 2: Live successor via --supersedes and gate inheritance
# --------------------------------------------------------------------------------------


def test_supersedes_inherits_release_gate_and_satisfies_check(tmp_path: Path) -> None:
    repo, rb = _init_repo(tmp_path, stamp_cutover="2026-12-19")
    _make_plan(rb, id6="20orig", status="to-review", blocks_release="next", order=1)
    _make_plan(rb, id6="20repl", status="draft", order=2)

    res_link = run_cli_inproc(
        "ipd",
        "set",
        "to-review",
        "20repl",
        "--supersedes",
        "20orig",
        "--no-commit",
        cwd=repo,
    )
    assert res_link.returncode == 0, res_link.stdout + res_link.stderr

    st = _read_plan_state(repo, "20repl")
    assert st.fields.get("supersedes") == "20orig"
    assert st.fields.get("blocks_release") == "next"

    res_show = run_cli_inproc("show", "20repl", "--format", "json", cwd=repo)
    assert res_show.returncode == 0, res_show.stdout + res_show.stderr
    assert "20orig" in res_show.stdout
    assert "next" in res_show.stdout

    res_att = run_cli_inproc("attention", "--format", "json", cwd=repo)
    assert res_att.returncode == 0, res_att.stdout + res_att.stderr
    att_data = json.loads(res_att.stdout)
    repl_items = [
        it
        for it in (att_data.get("items") or [])
        if it.get("id") == "20repl"
        or it.get("id6") == "20repl"
        or "20repl" in str(it.get("path", ""))
    ]
    assert len(repl_items) == 1, att_data
    assert repl_items[0].get("blocks_release") == "next"
    assert repl_items[0].get("attention_class") not in ("done", "parked")

    res_retire = run_cli_inproc(
        "ipd",
        "set",
        "superseded",
        "20orig",
        "-m",
        "superseded by 20repl",
        "--no-commit",
        cwd=repo,
    )
    assert res_retire.returncode == 0, res_retire.stdout + res_retire.stderr

    for cmd in (
        ("check", "release-gates", "--agent"),
        ("check", "all", "--agent"),
    ):
        res = run_cli_inproc(*cmd, cwd=repo)
        combined = res.stdout + res.stderr
        assert "check.superseded-plan-release-gate-dropped" not in combined, combined


@pytest.mark.core
def test_untyped_aw_set_supersedes_inherits_release_gate(tmp_path: Path) -> None:
    repo, rb = _init_repo(tmp_path, stamp_cutover="2026-12-19")
    _make_plan(rb, id6="21orig", status="to-review", blocks_release="next", order=1)
    _make_plan(rb, id6="21repl", status="draft", order=2)

    res = run_cli_inproc(
        "set",
        "to-review",
        "21repl",
        "--supersedes",
        "21orig",
        "--no-commit",
        cwd=repo,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    st = _read_plan_state(repo, "21repl")
    assert st.fields.get("supersedes") == "21orig"
    assert st.fields.get("blocks_release") == "next"


# --------------------------------------------------------------------------------------
# Scenario group 3: Shipped successor, chained supersession, gate loss, and cycles
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_shipped_successor_keeps_superseded_origin_clean(tmp_path: Path) -> None:
    repo, rb = _init_repo(tmp_path, stamp_cutover="2026-12-19")
    _make_plan(rb, id6="30orig", status="superseded", blocks_release="next", order=1)
    _make_plan(
        rb,
        id6="30repl",
        status="executed",
        blocks_release="next",
        supersedes="30orig",
        order=2,
    )

    findings = check_engine.check_retired_plan_release_gates(repo)
    assert findings == []


def test_chained_supersession_and_subsequent_gate_loss(tmp_path: Path) -> None:
    repo, rb = _init_repo(tmp_path, stamp_cutover="2026-12-19")
    _make_plan(rb, id6="31orig", status="to-review", blocks_release="next", order=1)
    _make_plan(rb, id6="31rep1", status="draft", order=2)
    _make_plan(rb, id6="31rep2", status="draft", order=3)

    assert (
        run_cli_inproc(
            "ipd",
            "set",
            "to-review",
            "31rep1",
            "--supersedes",
            "31orig",
            "--no-commit",
            cwd=repo,
        ).returncode
        == 0
    )
    assert (
        run_cli_inproc(
            "ipd",
            "set",
            "superseded",
            "31orig",
            "-m",
            "replaced by 31rep1",
            "--no-commit",
            cwd=repo,
        ).returncode
        == 0
    )
    assert (
        run_cli_inproc(
            "ipd",
            "set",
            "to-review",
            "31rep2",
            "--supersedes",
            "31rep1",
            "--no-commit",
            cwd=repo,
        ).returncode
        == 0
    )
    assert (
        run_cli_inproc(
            "ipd",
            "set",
            "superseded",
            "31rep1",
            "-m",
            "replaced by 31rep2",
            "--no-commit",
            cwd=repo,
        ).returncode
        == 0
    )

    assert _read_plan_state(repo, "31rep2").fields.get("blocks_release") == "next"
    assert check_engine.check_retired_plan_release_gates(repo) == []

    # Dropping the release gate on the final live successor flags the chain again.
    res_drop = run_cli_inproc(
        "ipd",
        "set",
        "to-review",
        "31rep2",
        "--blocks-release",
        "-",
        "--no-commit",
        cwd=repo,
    )
    assert res_drop.returncode == 0, res_drop.stdout + res_drop.stderr
    findings_after_drop = check_engine.check_retired_plan_release_gates(repo)
    flagged_text = "\n".join(d.detail for d in findings_after_drop)
    assert "31orig" in flagged_text
    assert "31rep1" in flagged_text

    # Restore gate on 31rep2, then retire 31rep2 as not-executed without another successor.
    assert (
        run_cli_inproc(
            "ipd",
            "set",
            "to-review",
            "31rep2",
            "--blocks-release",
            "next",
            "--no-commit",
            cwd=repo,
        ).returncode
        == 0
    )
    assert check_engine.check_retired_plan_release_gates(repo) == []

    res_ne = run_cli_inproc(
        "ipd",
        "set",
        "not-executed",
        "31rep2",
        "-m",
        "abandoned",
        "--no-commit",
        cwd=repo,
    )
    assert res_ne.returncode == 0, res_ne.stdout + res_ne.stderr
    findings_after_ne = check_engine.check_retired_plan_release_gates(repo)
    flagged_ne = "\n".join(d.detail for d in findings_after_ne)
    assert "31orig" in flagged_ne
    assert "31rep1" in flagged_ne


def test_supersedes_cycle_terminates_and_flags_dropped_gate(tmp_path: Path) -> None:
    repo, rb = _init_repo(tmp_path, stamp_cutover="2026-12-19")
    _make_plan(
        rb,
        id6="32cyc1",
        status="superseded",
        blocks_release="next",
        supersedes="32cyc2",
        order=1,
    )
    _make_plan(
        rb,
        id6="32cyc2",
        status="superseded",
        blocks_release="next",
        supersedes="32cyc1",
        order=2,
    )

    findings = check_engine.check_retired_plan_release_gates(repo)
    assert len(findings) == 2
    assert all(d.rule == "check.superseded-plan-release-gate-dropped" for d in findings)
    details = "\n".join(d.detail for d in findings)
    assert "32cyc1" in details and "32cyc2" in details


# --------------------------------------------------------------------------------------
# Scenario group 4: Exemptions, split_from, and cutover behavior
# --------------------------------------------------------------------------------------


def test_explicit_degate_and_split_from_and_exemptions(tmp_path: Path) -> None:
    repo, rb = _init_repo(tmp_path, stamp_cutover="2026-12-19")

    # (a) Explicit de-gate clears the finding.
    _make_plan(rb, id6="40degt", status="to-review", blocks_release="next", order=1)
    assert (
        run_cli_inproc(
            "ipd",
            "set",
            "superseded",
            "40degt",
            "-m",
            "superseded",
            "--no-commit",
            cwd=repo,
        ).returncode
        == 0
    )
    assert any(
        "40degt" in d.detail
        for d in check_engine.check_retired_plan_release_gates(repo)
    )
    res_clear = run_cli_inproc(
        "ipd",
        "set",
        "superseded",
        "40degt",
        "--blocks-release",
        "-",
        "-m",
        "gate moved elsewhere",
        "--no-commit",
        cwd=repo,
    )
    assert res_clear.returncode == 0, res_clear.stdout + res_clear.stderr
    assert not any(
        "40degt" in d.detail
        for d in check_engine.check_retired_plan_release_gates(repo)
    )

    # (b) Live split_from successor carrying matching gate clears the finding.
    _make_plan(rb, id6="40splt", status="superseded", blocks_release="next", order=2)
    _make_plan(
        rb,
        id6="40chld",
        status="to-review",
        blocks_release="next",
        split_from="40splt",
        order=3,
    )
    assert not any(
        "40splt" in d.detail
        for d in check_engine.check_retired_plan_release_gates(repo)
    )

    # (c) Superseded plan carrying from_backlog is skipped (governed by evaluate_blocking_close).
    rb.backlog(
        id6="40bklg",
        title="Tracked backlog item",
        status="graduated",
        when="2026-12-19",
        blocks_release="next",
        priority="medium",
        work_kind="feature",
    )
    _make_plan(
        rb,
        id6="40fbpl",
        status="superseded",
        blocks_release="next",
        from_backlog="40bklg",
        order=4,
    )
    assert not any(
        "40fbpl" in d.detail
        for d in check_engine.check_retired_plan_release_gates(repo)
    )

    # (d) not-executed gate-only plan is skipped.
    _make_plan(rb, id6="40nepl", status="not-executed", blocks_release="next", order=5)
    assert not any(
        "40nepl" in d.detail
        for d in check_engine.check_retired_plan_release_gates(repo)
    )


@pytest.mark.core
def test_cutover_grandfathering_and_sync_cutovers_on_install(tmp_path: Path) -> None:
    assert "retired_plan_gate" in config.KNOWN_FEATURE_CUTOVERS
    assert config.KNOWN_FEATURE_CUTOVERS["retired_plan_gate"] == "2026-12-19"

    # Unstamped repository fails open.
    repo_unstamped, rb_u = _init_repo(tmp_path / "unstamped", stamp_cutover=None)
    _make_plan(
        rb_u,
        id6="41unst",
        status="superseded",
        blocks_release="next",
        when="2026-12-19",
    )
    assert check_engine.check_retired_plan_release_gates(repo_unstamped) == []

    # sync_cutovers_on_install stamps retired_plan_gate into project.json.
    stamped = config.sync_cutovers_on_install(repo_unstamped)
    assert "retired_plan_gate" in stamped
    proj_data = json.loads(
        (repo_unstamped / ".aw" / "config" / "project.json").read_text(encoding="utf-8")
    )
    assert "retired_plan_gate" in (proj_data.get("cutovers") or {})

    # Pre-cutover retirement is grandfathered even when cutover is stamped.
    repo_pre, rb_p = _init_repo(tmp_path / "precut", stamp_cutover="2026-12-19")
    _make_plan(
        rb_p,
        id6="41hist",
        status="superseded",
        blocks_release="next",
        when="2026-11-25",
    )
    _rewrite_log_dates(repo_pre, "41hist", "2026-11-25")
    assert check_engine.check_retired_plan_release_gates(repo_pre) == []


# --------------------------------------------------------------------------------------
# Scenario group 5: --supersedes CLI validation
# --------------------------------------------------------------------------------------


def test_supersedes_clear_override_and_validation_refusals(tmp_path: Path) -> None:
    repo, rb = _init_repo(tmp_path, stamp_cutover="2026-12-19")
    _make_plan(rb, id6="50orig", status="to-review", blocks_release="next", order=1)
    _make_plan(rb, id6="50rep1", status="to-review", order=2)
    _make_plan(rb, id6="50rep2", status="to-review", order=3)
    rb.release(
        id6="rel002",
        version="2.0.0",
        status="blocked",
        when="2026-12-02",
        summary="Later release",
    )
    _make_plan(rb, id6="50rep3", status="to-review", blocks_release="rel002", order=4)
    rb.backlog(
        id6="50bklg",
        title="Some backlog",
        status="open",
        when="2026-12-19",
        priority="medium",
        work_kind="feature",
    )

    # Existing blocks_release on replacement is preserved rather than overwritten.
    res_keep = run_cli_inproc(
        "ipd",
        "set",
        "to-review",
        "50rep3",
        "--supersedes",
        "50orig",
        "--no-commit",
        cwd=repo,
    )
    assert res_keep.returncode == 0, res_keep.stdout + res_keep.stderr
    st3 = _read_plan_state(repo, "50rep3")
    assert st3.fields.get("supersedes") == "50orig"
    assert st3.fields.get("blocks_release") == "rel002"

    # Explicit --blocks-release - overrides inheritance.
    res_ov = run_cli_inproc(
        "ipd",
        "set",
        "to-review",
        "50rep1",
        "--supersedes",
        "50orig",
        "--blocks-release",
        "-",
        "--no-commit",
        cwd=repo,
    )
    assert res_ov.returncode == 0, res_ov.stdout + res_ov.stderr
    st1 = _read_plan_state(repo, "50rep1")
    assert st1.fields.get("supersedes") == "50orig"
    assert st1.fields.get("blocks_release") is None

    # --supersedes - clears the field.
    res_clr = run_cli_inproc(
        "ipd",
        "set",
        "to-review",
        "50rep1",
        "--supersedes",
        "-",
        "--no-commit",
        cwd=repo,
    )
    assert res_clr.returncode == 0, res_clr.stdout + res_clr.stderr
    assert _read_plan_state(repo, "50rep1").fields.get("supersedes") is None

    # Snapshot logs before invalid calls to verify zero partial mutation.
    rep2_log = repo / ".aw" / "records" / "meta" / "50rep2.jsonl"
    bklg_log = repo / ".aw" / "records" / "meta" / "50bklg.jsonl"
    rep2_before = rep2_log.read_text(encoding="utf-8")
    bklg_before = bklg_log.read_text(encoding="utf-8")

    # Self-supersession exits 2 without mutation.
    res_self = run_cli_inproc(
        "ipd",
        "set",
        "to-review",
        "50rep2",
        "--supersedes",
        "50rep2",
        "--no-commit",
        cwd=repo,
    )
    assert res_self.returncode == 2
    assert rep2_log.read_text(encoding="utf-8") == rep2_before

    # Unresolvable plan ID exits 2 without mutation.
    res_missing = run_cli_inproc(
        "ipd",
        "set",
        "to-review",
        "50rep2",
        "--supersedes",
        "99zzz9",
        "--no-commit",
        cwd=repo,
    )
    assert res_missing.returncode == 2
    assert rep2_log.read_text(encoding="utf-8") == rep2_before

    # Malformed ID exits 2 without mutation.
    res_bad = run_cli_inproc(
        "ipd",
        "set",
        "to-review",
        "50rep2",
        "--supersedes",
        "not-an-id!",
        "--no-commit",
        cwd=repo,
    )
    assert res_bad.returncode == 2
    assert rep2_log.read_text(encoding="utf-8") == rep2_before

    # Unsupported record type (backlog) via `aw set` exits 2 without mutation.
    res_type = run_cli_inproc(
        "set",
        "open",
        "50bklg",
        "--supersedes",
        "50orig",
        "--no-commit",
        cwd=repo,
    )
    assert res_type.returncode == 2
    assert bklg_log.read_text(encoding="utf-8") == bklg_before


# --------------------------------------------------------------------------------------
# Scenario group 6: Live plan with executed:<retired> edge
# --------------------------------------------------------------------------------------


def test_retired_dependency_target_detected_across_all_surfaces(tmp_path: Path) -> None:
    repo, rb = _init_repo(tmp_path, stamp_cutover="2026-12-19", with_git=True)
    _make_plan(rb, id6="60sup1", status="superseded", order=1)
    _make_plan(rb, id6="60ne01", status="not-executed", order=2)
    _make_plan(rb, id6="60exec", status="executed", order=3)
    _make_plan(rb, id6="60live", status="to-review", order=4)

    dep_sup = _make_plan(
        rb,
        id6="60deps",
        status="approved",
        item_dependencies="executed:60sup1",
        readiness="go",
        order=5,
    )
    dep_ne = _make_plan(
        rb,
        id6="60depn",
        status="to-review",
        item_dependencies="executed:60ne01",
        order=6,
    )
    # Clean live plan targeting executed and pending plans.
    dep_ok = _make_plan(
        rb,
        id6="60depo",
        status="to-review",
        item_dependencies="executed:60exec, executed:60live",
        order=7,
    )
    # Retired owning plan with a historical edge to another retired plan must stay clean.
    _make_plan(
        rb,
        id6="60hist",
        status="superseded",
        item_dependencies="executed:60sup1",
        order=8,
    )

    spec = check_engine.rule_spec(ipd_schema.RULE_IPD_DEP_RETIRED_TARGET)
    assert spec.severity == "error"
    assert spec.invariant == "I-08"

    # 1. aw check plans and aw check all
    for cmd in (("check", "plans", "--json"), ("check", "all", "--json")):
        res = run_cli_inproc(*cmd, cwd=repo)
        assert res.returncode != 0, res.stdout + res.stderr
        payload = json.loads(res.stdout)
        diags = [
            d
            for d in (payload.get("diagnostics") or [])
            if d.get("rule") == ipd_schema.RULE_IPD_DEP_RETIRED_TARGET
        ]
        assert len(diags) == 2, payload
        details = "\n".join(d["detail"] for d in diags)
        locs = "\n".join(d["location"] for d in diags)
        assert "executed:60sup1" in details
        assert "superseded" in details
        assert "executed:60ne01" in details
        assert "not-executed" in details
        assert "60depo" not in locs
        assert "60hist" not in locs

    # 2. aw ipd lint --phase pre-execution
    res_lint = run_cli_inproc(
        "ipd",
        "lint",
        str(dep_sup),
        "--phase",
        "pre-execution",
        "--agent",
        cwd=repo,
    )
    assert res_lint.returncode != 0, res_lint.stdout + res_lint.stderr
    assert ipd_schema.RULE_IPD_DEP_RETIRED_TARGET in (res_lint.stdout + res_lint.stderr)

    # 3. runner_shared.preflight_dependency_findings (both execute and review actions)
    pf_exec = runner_shared.preflight_dependency_findings(repo, [dep_sup])
    assert any(
        rule == ipd_schema.RULE_IPD_DEP_RETIRED_TARGET for _, rule, _ in pf_exec
    ), pf_exec
    pf_rev = runner_shared.preflight_dependency_findings(repo, [dep_ne])
    assert any(
        rule == ipd_schema.RULE_IPD_DEP_RETIRED_TARGET for _, rule, _ in pf_rev
    ), pf_rev
    pf_ok = runner_shared.preflight_dependency_findings(repo, [dep_ok])
    assert not any(
        rule == ipd_schema.RULE_IPD_DEP_RETIRED_TARGET for _, rule, _ in pf_ok
    ), pf_ok

    # Explicit include_retired=True must still never flag a retired owning plan.
    all_dep_drift = check_engine.evaluate_ipd_dependencies(
        repo, phase="pre-execution", include_retired=True
    )
    retired_owner_hits = [
        d
        for d in all_dep_drift
        if d.rule == ipd_schema.RULE_IPD_DEP_RETIRED_TARGET and "60hist" in d.location
    ]
    assert retired_owner_hits == []

    # 4. Pre-commit hook on staged live plan with retired target.
    subprocess.run(
        [
            "git",
            "add",
            "--",
            str(dep_sup.relative_to(repo)),
            ".aw/records/meta/60deps.jsonl",
        ],
        cwd=str(repo),
        check=True,
        capture_output=True,
    )
    hook_rc, hook_msgs = dep_hook.check(repo)
    assert hook_rc == 1
    assert any(
        ipd_schema.RULE_IPD_DEP_RETIRED_TARGET in m for m in hook_msgs
    ), hook_msgs

    # 5. Retargeting via `aw ipd dependencies set` clears the finding.
    res_retarget_s = run_cli_inproc(
        "ipd",
        "dependencies",
        "set",
        "60deps",
        "executed:60live",
        cwd=repo,
    )
    assert res_retarget_s.returncode == 0, res_retarget_s.stdout + res_retarget_s.stderr
    res_retarget_n = run_cli_inproc(
        "ipd",
        "dependencies",
        "set",
        "60depn",
        "executed:60live",
        cwd=repo,
    )
    assert res_retarget_n.returncode == 0, res_retarget_n.stdout + res_retarget_n.stderr

    after = check_engine.evaluate_ipd_dependencies(repo, phase="pre-execution")
    assert not any(
        d.rule == ipd_schema.RULE_IPD_DEP_RETIRED_TARGET for d in after
    ), after

"""Core behavioral tests for log-aware research_cmd, research_refs, and research_archive (61muy-buy37)."""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import List, Tuple

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import cli
from agent_workflows import research_archive as ra
from agent_workflows import research_cmd as rcmd
from agent_workflows import research_contract as R
from agent_workflows import research_index as ri
from agent_workflows import research_refs as rrefs

pytestmark = pytest.mark.core


def _init_log_repo(tmp_path: Path, *, name: str = "repo", git: bool = True) -> Path:
    repo = tmp_path / name
    for sub in (
        ".aw/config",
        ".aw/state",
        ".aw/records/meta",
        ".aw/records/research",
    ):
        (repo / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "metadata_schema": 2,
                "records_backend": "repository",
                "placements": {"records": "target-tracked"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (repo / ".gitignore").write_text(".aw/state/runtime/\n", encoding="utf-8")
    if git:
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
        )
        subprocess.run(
            ["git", "config", "user.name", "Test User"], cwd=repo, check=True
        )
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)
    return repo


def _git_commit_all(repo: Path, msg: str = "seed") -> None:
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", msg], cwd=repo, check=True)


def _git_last_commit_files(repo: Path) -> List[str]:
    proc = subprocess.run(
        ["git", "log", "-1", "--name-only", "--pretty=format:"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def _run_cli(repo: Path, argv: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    if (
        len(argv) >= 2
        and argv[0] == "research"
        and argv[1] in ("new", "new-comparison")
    ):
        full_argv = [argv[0], argv[1], str(repo), *argv[2:]]
    else:
        full_argv = [*argv, "--dir", str(repo)]
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(full_argv)
        except SystemExit as exc:
            rc = int(exc.code or 0)
    return rc, out.getvalue(), err.getvalue()


def _find_research_doc(repo: Path, id6: str) -> Path:
    rroot = repo / ".aw" / "records" / "research"
    matches = [
        p
        for p in rroot.rglob(f"*{id6}*.md")
        if p.is_file() and R.companion_owner_stem(p, rroot) is None
    ]
    assert len(matches) == 1, f"expected 1 research doc for {id6}, got {matches}"
    return matches[0]


def test_research_new_and_new_comparison_persist_complete_log_metadata(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path, name="create-repo")
    rroot = repo / ".aw" / "records" / "research"
    ctx = meta.legacy_context(repo)

    # Status-bearing findings record via CLI
    rc, out, err = _run_cli(
        repo,
        [
            "research",
            "new",
            "--kind",
            "findings",
            "--slug",
            "cache-latency",
            "--summary",
            "Benchmark cache latency across tiers",
            "--set",
            "bench01",
            "--order",
            "2",
            "--topic",
            "perf,cache",
            "--priority",
            "high",
            "--model",
            "gpt-56",
            "--date",
            "20261126",
            "--apply",
        ],
    )
    assert rc == 0, f"findings create failed: {out}\n{err}"

    # Statusless research-prompt record via CLI
    rc_p, out_p, err_p = _run_cli(
        repo,
        [
            "research",
            "new",
            "--kind",
            "research-prompt",
            "--slug",
            "cache-prompt",
            "--summary",
            "Prompt for cache latency study",
            "--set",
            "bench01",
            "--order",
            "0",
            "--topic",
            "perf",
            "--date",
            "20261126",
            "--apply",
        ],
    )
    assert rc_p == 0, f"prompt create failed: {out_p}\n{err_p}"

    # Multi-model comparison scaffold via CLI
    rc_c, out_c, err_c = _run_cli(
        repo,
        [
            "research",
            "new-comparison",
            "--set",
            "cmp01",
            "--slug",
            "storage-engine",
            "--models",
            "gpt-56,sonnet5",
            "--summary",
            "Compare storage engines",
            "--topic",
            "storage,db",
            "--date",
            "20261126",
            "--apply",
        ],
    )
    assert rc_c == 0, f"new-comparison failed: {out_c}\n{err_c}"

    entries, scan_drift = ri._scan_docs(rroot)
    assert scan_drift == [], f"unexpected scan drift: {scan_drift}"
    assert len(entries) == 6  # 2 from new + 4 from new-comparison (00, 01, 02, 03)

    by_slug_kind = {(e.set_id, e.order, e.kind): e for e in entries}

    # Check status-bearing findings record
    e_find = by_slug_kind[("bench01", "02", "findings")]
    assert e_find.status == "todo"
    assert e_find.priority == "high"
    assert e_find.topic == ["perf", "cache"]
    assert e_find.model == "gpt56"
    assert e_find.outcome == "none-yet"
    assert e_find.summary == "Benchmark cache latency across tiers"
    assert e_find.created == "20261126"

    st_find = meta.read(e_find.id6, project_context=ctx)
    assert st_find.status == "todo"
    assert st_find.fields["created"] == "20261126"
    assert st_find.fields["set"] == "bench01"
    assert st_find.fields["order"] == 2
    assert st_find.fields["topic"] == ["perf", "cache"]
    assert st_find.fields["model"] == "gpt56"
    assert st_find.fields["research_kind"] == "findings"
    assert st_find.fields["outcome"] == "none-yet"
    assert st_find.fields["summary"] == "Benchmark cache latency across tiers"
    assert st_find.fields["consumed_by"] == []
    assert st_find.fields["priority"] == "high"
    assert st_find.fields["short_description"] == "Benchmark cache latency across tiers"

    find_text = (rroot / e_find.path).read_text(encoding="utf-8")
    assert find_text.count("aw-managed:") == 1
    parsed_find_mirror = meta.parse_artifact_mirror(find_text, allow_statusless=True)
    assert parsed_find_mirror == {"id": e_find.id6, "status": "todo"}

    # Check statusless research-prompt keeps 1-key id-only mirror and zero duplicate banner
    e_prompt = by_slug_kind[("bench01", "00", "research-prompt")]
    assert e_prompt.status == ""
    assert e_prompt.topic == ["perf"]
    assert e_prompt.summary == "Prompt for cache latency study"
    st_prompt = meta.read(e_prompt.id6, project_context=ctx)
    assert st_prompt.status is None
    prompt_create_fields = meta.history(e_prompt.id6, project_context=ctx)[0]["fields"]
    assert "status" not in prompt_create_fields
    assert st_prompt.fields["research_kind"] == "research-prompt"
    assert st_prompt.fields["created"] == "20261126"

    prompt_text = (rroot / e_prompt.path).read_text(encoding="utf-8")
    assert prompt_text.count("aw-managed:") == 1
    assert "status:" not in prompt_text
    parsed_prompt_mirror = meta.parse_artifact_mirror(
        prompt_text, allow_statusless=True
    )
    assert parsed_prompt_mirror == {"id": e_prompt.id6, "status": None}

    # Check comparison set records (00 prompt, 01/02 model reports, 03 reconciliation)
    e_cmp0 = by_slug_kind[("cmp01", "00", "research-prompt")]
    e_cmp1 = by_slug_kind[("cmp01", "01", "research-report")]
    e_cmp2 = by_slug_kind[("cmp01", "02", "research-report")]
    e_cmp3 = by_slug_kind[("cmp01", "03", "reconciliation-report")]
    assert e_cmp0.status == ""
    assert e_cmp1.status == "todo"
    assert e_cmp2.status == "todo"
    assert e_cmp3.status == "todo"
    assert e_cmp1.topic == ["storage", "db"]
    assert e_cmp3.model == "reconciliation"
    assert "Compare storage engines" in e_cmp3.summary

    # Full check_drift passes clean
    drift = ri.check_drift(repo, rroot)
    assert drift == [], f"check_drift reported unexpected drift: {drift}"


def test_planned_file_compat_bom_status_none_and_uncommitted_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_log_repo(tmp_path, name="compat-repo")
    rroot = repo / ".aw" / "records" / "research"
    ctx = meta.legacy_context(repo)

    # plan_new and plan_new_comparison populate PlannedFile.fields and PlannedFile.id6
    planned_list, err = rcmd.plan_new(
        research_root=rroot,
        kind="findings",
        slug="alpha-study",
        summary="Alpha study summary",
        short_description="Alpha short desc",
        set_id="salpha",
        model="gpt-56",
        topic=["alpha"],
        date_str="20261126",
        priority="medium",
        order=1,
    )
    assert err is None and planned_list is not None and len(planned_list) == 1
    pf = planned_list[0]
    assert pf.id6 is not None and len(pf.id6) == 6
    assert pf.fields is not None
    assert pf.fields["created"] == "20261126"
    assert pf.fields["set"] == "salpha"
    assert pf.fields["order"] == 1
    assert pf.fields["topic"] == ["alpha"]
    assert pf.fields["model"] == "gpt56"
    assert pf.fields["research_kind"] == "findings"
    assert pf.fields["status"] == "todo"
    assert pf.fields["priority"] == "medium"
    assert pf.fields["short_description"] == "Alpha short desc"

    cmp_list, cmp_err = rcmd.plan_new_comparison(
        research_root=rroot,
        set_id="scmp",
        slug="beta",
        models=["gpt-56"],
        summary="Beta compare",
        topic=["beta"],
        date_str="20261126",
    )
    assert cmp_err is None and cmp_list is not None and len(cmp_list) == 3
    assert all(p.fields is not None and p.id6 is not None for p in cmp_list)
    assert "status" not in (cmp_list[0].fields or {})

    # 2-arg PlannedFile(path, content) backward compatibility with UTF-8 BOM + full frontmatter
    legacy_path = rroot / "20261126-leg01-01-leg101-legacy-compat.notes.md"
    legacy_fm = rcmd.build_frontmatter(
        id6="leg101",
        created="20261126",
        set_id="leg01",
        order="01",
        topic=["compat"],
        model=None,
        kind="notes",
        status="todo",
        outcome="none-yet",
        summary="Legacy two-arg caller",
        consumed_by=[],
        priority="low",
    )
    two_arg = rcmd.PlannedFile(legacy_path, "\ufeff" + legacy_fm + "# Body\nHello.\n")
    assert two_arg.fields is None and two_arg.id6 is None
    rcmd._write_planned_research_file(two_arg, research_root=rroot, overwrite=False)
    st_leg = meta.read("leg101", project_context=ctx)
    assert st_leg.status == "todo"
    assert st_leg.fields["set"] == "leg01"
    assert st_leg.fields["order"] == 1
    assert st_leg.fields["priority"] == "low"
    assert st_leg.fields["summary"] == "Legacy two-arg caller"
    leg_text = legacy_path.read_text(encoding="utf-8")
    assert leg_text.count("aw-managed:") == 1
    assert "# Body\nHello.\n" in leg_text

    # PlannedFile with explicit status: None and leading BOM + existing mirror/banner
    prompt_path = rroot / "20261126-prm01-00-prm202-bom-prompt.research-prompt.md"
    raw_fields = {
        "created": "20261126",
        "set": "prm01",
        "order": 0,
        "topic": ["bom"],
        "model": None,
        "research_kind": "research-prompt",
        "status": None,
        "outcome": "none-yet",
        "summary": "Statusless prompt with None status key",
        "consumed_by": [],
    }
    bom_mirror = (
        "\ufeff---\nid: prm202\n---\n"
        "<!-- aw-managed: metadata lives in .aw/records/meta/prm202.jsonl; do not edit front matter by hand -->\n"
        "# Prompt Body\n"
    )
    pf_none = rcmd.PlannedFile(prompt_path, bom_mirror, fields=raw_fields, id6="prm202")
    rcmd._write_planned_research_file(pf_none, research_root=rroot, overwrite=False)
    # Caller's original dict was copied, not mutated
    assert "status" in raw_fields
    st_prm = meta.read("prm202", project_context=ctx)
    assert st_prm.status is None
    prm_create_fields = meta.history("prm202", project_context=ctx)[0]["fields"]
    assert "status" not in prm_create_fields
    prm_text = prompt_path.read_text(encoding="utf-8")
    assert prm_text.count("aw-managed:") == 1
    assert "status:" not in prm_text
    assert prm_text.endswith("# Prompt Body\n")

    # Uncommitted _meta.create must raise RuntimeError (and exit non-zero through _emit_and_write)
    monkeypatch.setattr(
        meta,
        "create",
        lambda *a, **kw: {"committed": False, "error": "simulated write refusal"},
    )
    with pytest.raises(RuntimeError, match="simulated write refusal"):
        rcmd._write_planned_research_file(pf, research_root=rroot, overwrite=False)
    rc_fail = rcmd._emit_and_write([pf], apply=True, overwrite=False)
    assert rc_fail == 2


def test_research_mv_and_set_assign_atomic_rename_companion_and_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_log_repo(tmp_path, name="refs-repo")
    rroot = repo / ".aw" / "records" / "research"
    ctx = meta.legacy_context(repo)

    # Seed two research records through aw research new --apply
    rc1, o1, e1 = _run_cli(
        repo,
        [
            "research",
            "new",
            "--kind",
            "notes",
            "--slug",
            "orig-one",
            "--summary",
            "First research note",
            "--set",
            "oldset",
            "--order",
            "1",
            "--topic",
            "t1",
            "--date",
            "20261120",
            "--apply",
        ],
    )
    assert rc1 == 0, f"{o1}\n{e1}"
    rc2, o2, e2 = _run_cli(
        repo,
        [
            "research",
            "new",
            "--kind",
            "findings",
            "--slug",
            "orig-two",
            "--summary",
            "Second research note",
            "--set",
            "oldset",
            "--order",
            "2",
            "--topic",
            "t2",
            "--date",
            "20261120",
            "--apply",
        ],
    )
    assert rc2 == 0, f"{o2}\n{e2}"

    entries, drift = ri._scan_docs(rroot)
    assert drift == []
    by_order = {e.order: e for e in entries}
    id1 = by_order["01"].id6
    id2 = by_order["02"].id6

    # Attach a companion directory to doc 2 before committing seed state
    doc2 = _find_research_doc(repo, id2)
    comp2 = R.companion_dir_for(doc2)
    comp2.mkdir(parents=True)
    (comp2 / "figure.txt").write_text("chart data\n", encoding="utf-8")
    _git_commit_all(repo, "seed research records")

    # 1. Slug-only rename (empty event_fields): must still emit op="rename" and update state.path
    p_slug, err_slug = rrefs.plan_mv(rroot, id1, slug="renamed-slug", repo_root=repo)
    assert err_slug is None and p_slug is not None
    mr_slug = rrefs._apply_renames(
        repo, [p_slug], apply=True, verb="rename", emit_human=False
    )
    assert mr_slug is not None and mr_slug.rc == 0
    assert f".aw/records/meta/{id1}.jsonl" in mr_slug.touched_paths
    assert not p_slug.old_path.exists() and p_slug.new_path.exists()
    st1 = meta.read(id1, project_context=ctx)
    assert st1.path == f"research/{p_slug.new_path.name}"
    hist1 = meta.history(id1, project_context=ctx)
    rename_evs = [ev for ev in hist1 if ev.get("op") == "rename"]
    assert len(rename_evs) == 1
    assert rename_evs[0]["path"] == f"research/{p_slug.new_path.name}"

    # 2. Same-path no-op rename: must NOT append op="rename" and touched_paths stays empty
    p_noop, err_noop = rrefs.plan_mv(rroot, id1, slug="renamed-slug", repo_root=repo)
    assert err_noop is None and p_noop is not None
    assert p_noop.old_path == p_noop.new_path
    mr_noop = rrefs._apply_renames(
        repo, [p_noop], apply=True, verb="rename", emit_human=False
    )
    assert mr_noop is not None and mr_noop.rc == 0
    assert mr_noop.touched_paths == ()
    hist1_after_noop = meta.history(id1, project_context=ctx)
    assert len([ev for ev in hist1_after_noop if ev.get("op") == "rename"]) == 1

    # 3. aw research mv --model --kind --apply, then aw rename research --order --apply
    rc_mv, o_mv, e_mv = _run_cli(
        repo,
        [
            "research",
            "mv",
            id1,
            "--model",
            "gpt-56",
            "--kind",
            "research-report",
            "--apply",
            "--no-commit",
        ],
    )
    assert rc_mv == 0, f"mv failed: {o_mv}\n{e_mv}"
    rc_ord, o_ord, e_ord = _run_cli(
        repo,
        [
            "rename",
            "research",
            id1,
            "--order",
            "5",
            "--apply",
            "--no-commit",
        ],
    )
    assert rc_ord == 0, f"rename --order failed: {o_ord}\n{e_ord}"
    doc1_new = _find_research_doc(repo, id1)
    st1_mv = meta.read(id1, project_context=ctx)
    assert st1_mv.path == f"research/{doc1_new.name}"
    assert st1_mv.order_nn == 5
    assert st1_mv.fields["model"] == "gpt56"
    assert st1_mv.fields["research_kind"] == "research-report"

    # Zero name-frontmatter-mismatch drift after mv
    _, drift_mv = ri._scan_docs(rroot)
    assert drift_mv == [], f"drift after mv: {drift_mv}"
    _git_commit_all(repo, "commit mv changes")

    # 4. aw research set-assign --set --order --date --apply --commit (with companion dir)
    rc_sa, o_sa, e_sa = _run_cli(
        repo,
        [
            "research",
            "set-assign",
            id1,
            id2,
            "--set",
            "newset",
            "--order",
            "10",
            "--date",
            "20261126",
            "--apply",
            "--commit",
        ],
    )
    assert rc_sa == 0, f"set-assign failed: {o_sa}\n{e_sa}"

    doc1_sa = _find_research_doc(repo, id1)
    doc2_sa = _find_research_doc(repo, id2)
    st1_sa = meta.read(id1, project_context=ctx)
    st2_sa = meta.read(id2, project_context=ctx)
    assert st1_sa.set_id == "newset" and st1_sa.order_nn == 10
    assert st1_sa.path == f"research/{doc1_sa.name}"
    assert st2_sa.set_id == "newset" and st2_sa.order_nn == 11
    assert st2_sa.path == f"research/{doc2_sa.name}"
    # Companion directory moved alongside doc 2
    new_comp2 = R.companion_dir_for(doc2_sa)
    assert not comp2.exists()
    assert (new_comp2 / "figure.txt").read_text(encoding="utf-8") == "chart data\n"
    # Companion logs committed by --commit
    committed = _git_last_commit_files(repo)
    assert f".aw/records/meta/{id1}.jsonl" in committed
    assert f".aw/records/meta/{id2}.jsonl" in committed
    # Clean index scan
    _, drift_sa = ri._scan_docs(rroot)
    assert drift_sa == [], f"drift after set-assign: {drift_sa}"

    # 5. Pre-validation atomicity on multi-id set-assign: if the 2nd item fails dry_run,
    # the 1st item is completely untouched (file, log, and companion dir).
    plans_batch, err_batch = rrefs.plan_set_assign(
        rroot, [id1, id2], "atomset", "20261126", start_order=20, repo_root=repo
    )
    assert err_batch is None and plans_batch is not None and len(plans_batch) == 2
    orig_append = meta.append

    def _fail_second_dry_run(id6_arg, events_arg, **kwargs):
        if kwargs.get("dry_run") and id6_arg == id2:
            raise ValueError("simulated pre-validation failure on second item")
        return orig_append(id6_arg, events_arg, **kwargs)

    monkeypatch.setattr(meta, "append", _fail_second_dry_run)
    with pytest.raises(ValueError, match="simulated pre-validation failure"):
        rrefs._apply_renames(
            repo, plans_batch, apply=True, verb="group", emit_human=False
        )
    # Neither file nor companion dir moved
    assert doc1_sa.exists() and doc2_sa.exists()
    assert not plans_batch[0].new_path.exists() and not plans_batch[1].new_path.exists()
    assert meta.read(id1, project_context=ctx).set_id == "newset"

    # 6. Non-swallowed append warning/failure in _apply_renames
    p_bad1, _ = rrefs.plan_mv(rroot, id1, slug="should-not-move", repo_root=repo)
    assert p_bad1 is not None

    def _warn_append(id6_arg, events_arg, **kwargs):
        if kwargs.get("dry_run"):
            return orig_append(id6_arg, events_arg, **kwargs)
        return {
            "committed": True,
            "warning": "change recorded; run repair (step 3 failed)",
        }

    monkeypatch.setattr(meta, "append", _warn_append)
    with pytest.raises(RuntimeError, match="step 3 failed"):
        rrefs._apply_renames(
            repo, [p_bad1], apply=True, verb="rename", emit_human=False
        )
    # File was not duplicate-moved
    assert p_bad1.old_path.exists()
    assert not p_bad1.new_path.exists()


def test_research_archive_commit_promote_and_hot_companion_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_log_repo(tmp_path, name="archive-repo")
    rroot = repo / ".aw" / "records" / "research"
    ctx = meta.legacy_context(repo)

    # Seed three status-bearing docs
    for slug, order in (("to-archive", "1"), ("to-reference", "2"), ("to-active", "3")):
        rc, o, e = _run_cli(
            repo,
            [
                "research",
                "new",
                "--kind",
                "findings",
                "--slug",
                slug,
                "--summary",
                f"Summary for {slug}",
                "--set",
                "arch01",
                "--order",
                order,
                "--topic",
                "archive",
                "--date",
                "20261110",
                "--apply",
            ],
        )
        assert rc == 0, f"create {slug} failed: {o}\n{e}"

    entries, drift = ri._scan_docs(rroot)
    assert drift == []
    by_order = {e.order: e for e in entries}
    id_arch = by_order["01"].id6
    id_ref = by_order["02"].id6
    id_act = by_order["03"].id6

    # Add companion directories to the archive doc and the hot-to-hot active doc
    doc_arch = _find_research_doc(repo, id_arch)
    comp_arch = R.companion_dir_for(doc_arch)
    comp_arch.mkdir(parents=True)
    (comp_arch / "raw.csv").write_text("a,b\n1,2\n", encoding="utf-8")

    doc_act = _find_research_doc(repo, id_act)
    comp_act = R.companion_dir_for(doc_act)
    comp_act.mkdir(parents=True)
    (comp_act / "notes.txt").write_text("hot companion\n", encoding="utf-8")

    _git_commit_all(repo, "seed archive fixtures")

    # 1. aw archive research <id> --apply --commit
    rc_a, o_a, e_a = _run_cli(
        repo,
        ["archive", "research", id_arch, "--apply", "--commit"],
    )
    assert rc_a == 0, f"archive failed: {o_a}\n{e_a}"

    st_arch = meta.read(id_arch, project_context=ctx)
    assert st_arch.status == "archive"
    assert st_arch.path == f"research/archive/202611/{doc_arch.name}"
    arch_dst = rroot / "archive" / "202611" / doc_arch.name
    assert arch_dst.is_file() and not doc_arch.exists()
    assert meta.parse_artifact_mirror(
        arch_dst.read_text(encoding="utf-8"), allow_statusless=True
    ) == {"id": id_arch, "status": "archive"}
    assert (R.companion_dir_for(arch_dst) / "raw.csv").is_file()
    committed = _git_last_commit_files(repo)
    assert f".aw/records/meta/{id_arch}.jsonl" in committed
    assert f".aw/records/research/archive/202611/{doc_arch.name}" in committed

    # 2. aw research promote <id> --to reference --apply
    rc_r, o_r, e_r = _run_cli(
        repo,
        ["research", "promote", id_ref, "--to", "reference", "--apply"],
    )
    assert rc_r == 0, f"promote reference failed: {o_r}\n{e_r}"
    st_ref = meta.read(id_ref, project_context=ctx)
    ref_dst = _find_research_doc(repo, id_ref)
    assert st_ref.status == "reference"
    assert st_ref.path == f"research/reference/202611/{ref_dst.name}"
    assert meta.parse_artifact_mirror(
        ref_dst.read_text(encoding="utf-8"), allow_statusless=True
    ) == {"id": id_ref, "status": "reference"}

    # 3. Hot-to-hot todo -> active promote WITH companion directory via apply_moves
    mv_act, err_act = ra.plan_transition(rroot, id_act, "active")
    assert err_act is None and mv_act is not None
    assert mv_act.old_path == mv_act.new_path
    touched_act = ra.apply_moves(repo, rroot, [mv_act])
    assert f".aw/records/meta/{id_act}.jsonl" in touched_act
    st_act = meta.read(id_act, project_context=ctx)
    assert st_act.status == "active"
    assert st_act.path == f"research/{doc_act.name}"
    assert meta.parse_artifact_mirror(
        doc_act.read_text(encoding="utf-8"), allow_statusless=True
    ) == {"id": id_act, "status": "active"}
    assert (comp_act / "notes.txt").read_text(encoding="utf-8") == "hot companion\n"

    # Zero drift across all archived, promoted, and active docs
    _, drift_final = ri._scan_docs(rroot)
    assert drift_final == [], f"drift after archive/promote: {drift_final}"

    # 4. Step-3 warning from append must raise RuntimeError and NOT move companion dir
    mv_warn, err_warn = ra.plan_transition(rroot, id_act, "archive")
    assert err_warn is None and mv_warn is not None
    monkeypatch.setattr(
        meta,
        "append",
        lambda *a, **kw: {
            "committed": True,
            "warning": "change recorded; run repair (simulated move failure)",
        },
    )
    with pytest.raises(RuntimeError, match="simulated move failure"):
        ra.apply_moves(repo, rroot, [mv_warn])
    # Companion directory must stay at its original hot location
    assert (comp_act / "notes.txt").is_file()
    assert not R.companion_dir_for(mv_warn.new_path).exists()

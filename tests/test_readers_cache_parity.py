"""Cache-parity behavioral tests for moved readers (spec `45xew-rij49` AC-1a, AC-8, AC-18; IPD `33reh-nuq85` E-12 / V-12).

Exercises `aw find` (all types), `aw attention --format json`, `aw check meta --agent`,
`aw check all --agent`, and `aw ipd lint` across cold, warm, deleted, and corrupt SQLite cache
states, external edits outside `artifact_meta`, unparseable record replacements, the legacy
`.agents/` record root, and a companion-records fixture. Calls the real `aw` CLI and never reads
production source code.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Tuple
from unittest.mock import patch

import pytest

from agent_workflows import agent_schema, artifact_meta, cli, meta_cli
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core

_ALL_FIND_TYPES = (
    "plans",
    "specs",
    "backlog",
    "research",
    "prompts",
    "releases",
    "walkthroughs",
    "roadmaps",
)
_COMMANDS = ("find", "attention", "check_meta", "check_all", "ipd_lint")
_CACHE_STATES = ("cold", "warm", "deleted", "corrupt")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def _run_cli(argv: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdout", out), patch("sys.stderr", err):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else 1
    return rc, out.getvalue(), err.getvalue()


def _cache_files(state_root: Path) -> List[Path]:
    db = state_root / "index.db"
    return [
        db,
        Path(f"{db}-wal"),
        Path(f"{db}-shm"),
        Path(f"{db}-journal"),
    ]


def _delete_cache(state_root: Path) -> None:
    for p in _cache_files(state_root):
        if p.exists():
            p.unlink()


def _corrupt_cache(state_root: Path) -> None:
    _delete_cache(state_root)
    state_root.mkdir(parents=True, exist_ok=True)
    # Deterministic non-SQLite garbage bytes so corruption recovery is reproducible.
    garbage = bytes((i * 73 + 19) % 256 for i in range(4096))
    (state_root / "index.db").write_bytes(garbage)


def _plan_text(status: str = "draft") -> str:
    return str(
        RecordBuilder().plan(
            title="Clean Parity Plan",
            when="2026-11-01",
            plan_role="child",
            scope_paths="tests/test_readers_cache_parity.py",
            item_dependencies="none",
            status=status,
            work_kind="chore",
            priority="low",
            set="cset",
            order=1,
            highest_e_allocated="01",
            author="tester",
            review_depth="simple",
            id6="pln001",
            history=[f"- 2026-11-01 {status} (tester): fixture state"],
            open_questions="None.",
            body=(
                "## Goal\n\n"
                "Verify cache parity across all five moved reader surfaces.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "- [ ] E-01 Run parity command\n"
                "  - Depends on: none\n"
                "  - Expected outcome: command outputs match across cache states\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n\n"
                "- Core tests run via pytest.\n\n"
                "## Findings\n\n"
                "- None.\n\n"
                "## Proposed changes (ordered, validatable)\n\n"
                "1. Run parity assertions.\n\n"
                "## Deferred / out of scope (with reason)\n\n"
                "None.\n\n"
                "## Scope check\n\n"
                "- Over-scope: none.\n"
                "- Under-scope: none.\n\n"
                "## Required tests / validation\n\n"
                "Run pytest on the cache parity suite.\n\n"
                "## Spec / documentation sync\n\n"
                "N/A.\n\n"
                "## Open questions\n\n"
                "None.\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: paste pytest output showing every case passed\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required"
            ),
            raw_fields={
                "Concern": "Verify cache parity across reader commands.",
                "Scope": "Exercise cache states on a minimal fixture.",
            },
            text_only=True,
        )
    )


def _build_corpus_repo(tmp_path: Path, name: str = "corpus") -> Tuple[Path, Path]:
    repo = (tmp_path / name).resolve()
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")

    wf_dir = repo / ".aw" / "system" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "index.md").write_text("# Workflows\n", encoding="utf-8")

    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "metadata_schema": 2,
                "preset": "private-target",
                "role": "target",
                "placements": {
                    "system": "target-tracked",
                    "config_project": "target-tracked",
                    "config_local": "target-ignored",
                    "state_durable": "target-tracked",
                    "state_runtime": "target-ignored",
                    "records": "target-tracked",
                },
                "records_backend": "repository",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    recs = repo / ".aw" / "records"
    for sub in (
        "plans/pending",
        "specs/approved",
        "backlog/open",
        "research",
        "prompts/pending",
        "releases",
        "walkthroughs",
        "roadmaps",
    ):
        (recs / sub).mkdir(parents=True, exist_ok=True)

    builder = RecordBuilder(repo)
    plan_p = Path(
        builder.plan(
            title="Clean Parity Plan",
            when="2026-11-01",
            plan_role="child",
            scope_paths="tests/test_readers_cache_parity.py",
            item_dependencies="none",
            status="draft",
            work_kind="chore",
            priority="low",
            set="cset",
            order=1,
            slug="clean-plan",
            highest_e_allocated="01",
            author="tester",
            review_depth="simple",
            id6="pln001",
            history=["- 2026-11-01 draft (tester): fixture state"],
            open_questions="None.",
            body=(
                "## Goal\n\n"
                "Verify cache parity across all five moved reader surfaces.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "- [ ] E-01 Run parity command\n"
                "  - Depends on: none\n"
                "  - Expected outcome: command outputs match across cache states\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n\n"
                "- Core tests run via pytest.\n\n"
                "## Findings\n\n"
                "- None.\n\n"
                "## Proposed changes (ordered, validatable)\n\n"
                "1. Run parity assertions.\n\n"
                "## Deferred / out of scope (with reason)\n\n"
                "None.\n\n"
                "## Scope check\n\n"
                "- Over-scope: none.\n"
                "- Under-scope: none.\n\n"
                "## Required tests / validation\n\n"
                "Run pytest on the cache parity suite.\n\n"
                "## Spec / documentation sync\n\n"
                "N/A.\n\n"
                "## Open questions\n\n"
                "None.\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: paste pytest output showing every case passed\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required"
            ),
            raw_fields={
                "Concern": "Verify cache parity across reader commands.",
                "Scope": "Exercise cache states on a minimal fixture.",
            },
        )
    )

    builder.spec(
        title="Clean Spec",
        when="2026-11-01",
        id6="spc001",
        status="approved",
        set="spc001",
        order=1,
        slug="clean-spec",
        disposition="approved",
        history=["- 2026-11-01 approved (by-human): approved"],
        body="## Overview\n\nClean spec body.",
    )

    builder.backlog(
        id6="bkl001",
        status="open",
        set="bklset",
        order=1,
        slug="clean-item",
        disposition="open",
        priority="low",
        work_kind="chore",
        summary="Clean backlog item",
        when="2026-11-01",
        body="### Problem Statement\n\nClean backlog body.",
    )

    builder.research(
        id6="res001",
        when="2026-11-01",
        set="rset",
        order=1,
        slug="clean-study",
        topic=["cache"],
        model="claude",
        research_kind="research-report",
        status="reference",
        outcome="informational",
        summary="Clean study",
        consumed_by=[],
        body="# Clean Study\n\nStudy body.\n",
    )

    builder.materialize(
        "prompt",
        id6="prm001",
        fields={
            "prompt_kind": "research",
            "set": "pset",
            "order": 1,
            "status": "pending",
            "created_day": "2026-11-01",
            "short_description": "Clean prompt",
        },
        body="# Clean Prompt\n\nPrompt body.\n",
        destination="prompts/pending/20261101-pset-01-prm001-clean-prompt.research-prompt.md",
    )

    builder.release(
        version="1.0.0",
        when="2026-11-01",
        id6="rel001",
        status="planned",
        set="rel001",
        order=1,
        slug="v1-0-0",
        body="# Release: 1.0.0\n\n## Summary\n\nRelease body.\n",
    )

    builder.walkthrough(
        when="2026-11-01",
        id6="wlk001",
        set="wset",
        order=1,
        slug="clean-walkthrough",
        body="# Walkthrough: wset\n\n## Summary\n\nWalkthrough body.\n",
    )

    builder.materialize(
        "roadmap",
        id6="rmp001",
        fields={
            "title": "Clean Roadmap",
            "set": "rmset",
            "order": 1,
        },
        body="# Roadmap: Clean Roadmap\n\n## Summary\n\nRoadmap body.\n",
        destination="roadmaps/20261101-rmset-01-rmp001-clean-roadmap.roadmap.md",
    )

    _delete_cache(repo / ".aw" / "state")
    return repo, plan_p


def _normalize(text: str) -> str:
    return text.replace("\r\n", "\n")


def _invoke_surface(repo: Path, plan_p: Path, command: str) -> Tuple[int, str]:
    if command == "find":
        chunks: List[str] = []
        rc_final = 0
        for rec_type in _ALL_FIND_TYPES:
            rc, out, err = _run_cli(["find", rec_type, "--agent", "--dir", str(repo)])
            assert err == "", f"aw find {rec_type} wrote to stderr: {err!r}"
            if rc != 0:
                rc_final = rc
            chunks.append(f"=== {rec_type} (rc={rc}) ===\n{_normalize(out)}")
        return rc_final, "".join(chunks)

    if command == "attention":
        rc, out, err = _run_cli(
            ["attention", "--all", "--format", "json", "--dir", str(repo)]
        )
        assert err == "", f"aw attention wrote to stderr: {err!r}"
        return rc, _normalize(out)

    if command == "check_meta":
        rc, out, err = _run_cli(["check", "meta", "--agent", "--dir", str(repo)])
        assert err == "", f"aw check meta wrote to stderr: {err!r}"
        return rc, _normalize(out)

    if command == "check_all":
        rc, out, err = _run_cli(["check", "all", "--agent", "--dir", str(repo)])
        assert err == "", f"aw check all wrote to stderr: {err!r}"
        return rc, _normalize(out)

    if command == "ipd_lint":
        prev_cwd = os.getcwd()
        os.chdir(repo)
        try:
            rc, out, err = _run_cli(["ipd", "lint", "--agent"])
        finally:
            os.chdir(prev_cwd)
        assert err == "", f"aw ipd lint wrote to stderr: {err!r}"
        return rc, _normalize(out)

    raise ValueError(f"Unknown command: {command}")


# --------------------------------------------------------------------------------------------------
# 5 commands x 4 cache states = 20 cache-parity cases (AC-1a, AC-8)
# --------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def _corpus_template(tmp_path_factory: pytest.TempPathFactory) -> Tuple[Path, str]:
    """Build one canonical corpus repo per module so log timestamps match across all clones."""
    base = tmp_path_factory.mktemp("parity_corpus_tpl")
    repo, plan_p = _build_corpus_repo(base, "tpl")
    return repo, plan_p.relative_to(repo).as_posix()


def _clone_corpus(
    template: Tuple[Path, str], tmp_path: Path, name: str
) -> Tuple[Path, Path]:
    src, plan_rel = template
    dst = (tmp_path / name).resolve()
    shutil.copytree(src, dst)
    return dst, dst / plan_rel


@pytest.fixture(scope="module")
def _cold_references(
    tmp_path_factory: pytest.TempPathFactory,
    _corpus_template: Tuple[Path, str],
) -> Dict[str, Tuple[int, str]]:
    """Compute the cold-cache reference `(exit_code, output)` once per command."""
    refs: Dict[str, Tuple[int, str]] = {}
    base = tmp_path_factory.mktemp("parity_refs")
    for cmd in _COMMANDS:
        ref_repo, ref_plan = _clone_corpus(_corpus_template, base, f"ref_{cmd}")
        assert not (ref_repo / ".aw" / "state" / "index.db").exists()
        ref_rc, ref_out = _invoke_surface(ref_repo, ref_plan, cmd)
        assert ref_out.strip() != ""
        assert (
            ref_rc != 2
        ), f"{cmd} cold reference returned cannot-run (rc=2): {ref_out}"
        if cmd == "find":
            assert ref_rc == 0
            for expected_id in (
                "pln001",
                "spc001",
                "bkl001",
                "res001",
                "prm001",
                "rel001",
                "wlk001",
                "rmp001",
            ):
                assert expected_id in ref_out, f"find missing {expected_id}"
        elif cmd == "attention":
            assert ref_rc == 0
            att = json.loads(ref_out)
            assert att["valid"] is True
            att_ids = {it["id"] for it in att["items"]}
            assert {
                "pln001",
                "spc001",
                "bkl001",
                "res001",
                "prm001",
                "rel001",
            }.issubset(att_ids)
        elif cmd == "check_meta":
            meta_recs = [json.loads(ln) for ln in ref_out.splitlines() if ln.strip()]
            summary = next(r for r in meta_recs if r.get("kind") == "summary")
            assert summary["checked"] == 8
            assert summary["complete"] is True
        elif cmd == "check_all":
            chk = json.loads(ref_out)
            assert chk["verified"] is True
            assert chk["complete"] is True
        elif cmd == "ipd_lint":
            assert ref_rc == 0
            lint_res = json.loads(ref_out)
            assert lint_res["outcome"] == "clean"
        refs[cmd] = (ref_rc, ref_out)
    return refs


@pytest.mark.parametrize("command", _COMMANDS)
@pytest.mark.parametrize("cache_state", _CACHE_STATES)
def test_command_cache_state_parity(
    tmp_path: Path,
    _corpus_template: Tuple[Path, str],
    _cold_references: Dict[str, Tuple[int, str]],
    command: str,
    cache_state: str,
) -> None:
    ref_rc, ref_out = _cold_references[command]

    repo, plan_p = _clone_corpus(
        _corpus_template, tmp_path, f"target_{command}_{cache_state}"
    )
    state_dir = repo / ".aw" / "state"
    db_path = state_dir / "index.db"

    if cache_state == "cold":
        assert not db_path.exists()
    elif cache_state == "warm":
        rc_rb, _, err_rb = _run_cli(["index", "rebuild", "--agent", "--dir", str(repo)])
        assert rc_rb == 0 and err_rb == ""
        assert db_path.is_file()
        _invoke_surface(repo, plan_p, command)
        assert db_path.is_file()
    elif cache_state == "deleted":
        rc_rb, _, err_rb = _run_cli(["index", "rebuild", "--agent", "--dir", str(repo)])
        assert rc_rb == 0 and err_rb == ""
        assert db_path.is_file()
        _delete_cache(state_dir)
        assert not db_path.exists()
    elif cache_state == "corrupt":
        rc_rb, _, err_rb = _run_cli(["index", "rebuild", "--agent", "--dir", str(repo)])
        assert rc_rb == 0 and err_rb == ""
        assert db_path.is_file()
        _corrupt_cache(state_dir)
        assert db_path.is_file()

    got_rc, got_out = _invoke_surface(repo, plan_p, command)
    assert got_rc == ref_rc, (
        f"{command} ({cache_state}) rc={got_rc} != cold ref rc={ref_rc}\n"
        f"got:\n{got_out}\nref:\n{ref_out}"
    )
    assert (
        got_out == ref_out
    ), f"{command} ({cache_state}) output diverged from cold reference"
    if cache_state in ("warm", "corrupt"):
        assert (
            db_path.is_file()
        ), f"{command} ({cache_state}) did not leave a usable on-disk index.db"


# --------------------------------------------------------------------------------------------------
# External edit outside artifact_meta (simulating git pull)
# --------------------------------------------------------------------------------------------------


def test_external_status_edit_visible_without_rebuild(tmp_path: Path) -> None:
    repo, plan_p = _build_corpus_repo(tmp_path, "ext_edit")

    # Populate and warm the on-disk cache, then verify initial status is draft.
    rc_rb, _, err_rb = _run_cli(["index", "rebuild", "--agent", "--dir", str(repo)])
    assert rc_rb == 0 and err_rb == ""
    assert (repo / ".aw" / "state" / "index.db").is_file()

    rc_f0, out_f0, _ = _run_cli(
        ["find", "plans", "draft", "--paths", "--dir", str(repo)]
    )
    assert rc_f0 == 0
    assert "pln001" in out_f0

    rc_a0, out_a0, _ = _run_cli(
        ["attention", "--all", "--format", "json", "--dir", str(repo)]
    )
    assert rc_a0 == 0
    data0 = json.loads(out_a0)
    plan_item0 = next(it for it in data0["items"] if it["id"] == "pln001")
    assert plan_item0["native_status"] == "draft"

    # Mutate the authoritative log meta/pln001.jsonl and mirror directly on disk outside
    # artifact_meta (as git pull does).
    log_p = repo / ".aw" / "records" / "meta" / "pln001.jsonl"
    existing_lines = [
        ln for ln in log_p.read_text(encoding="utf-8").splitlines() if ln.strip()
    ]
    next_seq = len(existing_lines) + 1
    transition_ev = artifact_meta.encode_event(
        {
            "v": 1,
            "seq": next_seq,
            "append": next_seq,
            "at": "2026-11-02T00:00:00Z",
            "actor": {"tool": "git-pull"},
            "op": "transition",
            "from": "draft",
            "to": "to-review",
            "message": "external pull transition",
        }
    )
    log_p.write_text("\n".join(existing_lines) + "\n" + transition_ev, encoding="utf-8")
    plan_p.write_text(
        plan_p.read_text(encoding="utf-8").replace(
            "status: draft\n", "status: to-review\n", 1
        ),
        encoding="utf-8",
    )

    # Next aw find and aw attention must reflect the change with no rebuild.
    rc_f1, out_f1, _ = _run_cli(
        ["find", "plans", "to-review", "--paths", "--dir", str(repo)]
    )
    assert rc_f1 == 0
    assert "pln001" in out_f1

    rc_f_old, out_f_old, _ = _run_cli(
        ["find", "plans", "draft", "--paths", "--dir", str(repo)]
    )
    assert rc_f_old == 0
    assert "pln001" not in out_f_old

    rc_a1, out_a1, _ = _run_cli(
        ["attention", "--all", "--format", "json", "--dir", str(repo)]
    )
    assert rc_a1 == 0
    data1 = json.loads(out_a1)
    plan_item1 = next(it for it in data1["items"] if it["id"] == "pln001")
    assert plan_item1["native_status"] == "to-review"


# --------------------------------------------------------------------------------------------------
# Invalid / unparseable record replacement reported, not omitted and not served stale
# --------------------------------------------------------------------------------------------------


def test_invalid_replacement_reported_not_omitted_or_stale(tmp_path: Path) -> None:
    repo, plan_p = _build_corpus_repo(tmp_path, "invalid_replace")
    ctx = meta_cli.meta_context(repo)

    # Warm the cache with the valid draft plan.
    orig_plan_text = plan_p.read_text(encoding="utf-8")
    rc_a0, out_a0, _ = _run_cli(
        ["attention", "--all", "--format", "json", "--dir", str(repo)]
    )
    assert rc_a0 == 0
    assert json.loads(out_a0)["valid"] is True

    # Case 1: replace the record markdown file with invalid UTF-8 bytes -> attention flags unreadable.
    plan_p.write_bytes(b"\xff\xfe\x00\x00unparseable-record")
    rc_a1, out_a1, _ = _run_cli(
        ["attention", "--all", "--format", "json", "--dir", str(repo)]
    )
    assert rc_a1 == 1
    att1 = json.loads(out_a1)
    assert att1["valid"] is False
    assert all(it.get("id") != "pln001" for it in att1["items"])
    assert any(
        "pln001" in v.get("location", "") and v.get("rule") == "attention.unreadable"
        for v in att1["violations"]
    )

    # Case 1 (aw search): withholds non-UTF-8 plan_p, reports search.unreadable-record, keeps readable hits.
    rc_s1, out_s1, err_s1 = _run_cli(["search", "clean", "--agent", "--dir", str(repo)])
    assert rc_s1 == 0 and err_s1 == ""
    s1_rec = json.loads(out_s1.strip())
    assert s1_rec["kind"] == "result"
    assert s1_rec["outcome"] == "partial"
    assert s1_rec["complete"] is False
    assert s1_rec["exit"] == 0
    assert s1_rec["findings"] > 0
    assert s1_rec["matches"]
    assert all("pln001" not in m.get("path", "") for m in s1_rec["matches"])
    assert agent_schema.validate_agent_record(s1_rec) == []
    assert any(
        d.get("rule") == "search.unreadable-record"
        and "pln001" in d.get("location", "")
        for d in s1_rec.get("diagnostics", [])
    )

    # Case 2: restore valid markdown and corrupt the authoritative metadata log ->
    # artifact_meta.query marks incomplete, attention fails invalid, check meta emits meta.invalid-log.
    plan_p.write_text(orig_plan_text, encoding="utf-8")
    meta_dir = repo / ".aw" / "records" / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    (meta_dir / "pln001.jsonl").write_text("{corrupt json line\n", encoding="utf-8")

    q2 = artifact_meta.query(project_context=ctx)
    assert "pln001" in q2.incomplete
    assert all(st.id6 != "pln001" for st in q2)

    rc_a2, out_a2, _ = _run_cli(
        ["attention", "--all", "--format", "json", "--dir", str(repo)]
    )
    assert rc_a2 == 1
    att2 = json.loads(out_a2)
    assert att2["valid"] is False
    pln_rows2 = [it for it in att2["items"] if it.get("id") == "pln001"]
    assert not pln_rows2 or pln_rows2[0]["native_status"] != "draft"
    assert any(
        "pln001" in v.get("location", "") or "pln001" in v.get("detail", "")
        for v in att2["violations"]
    )

    rc_m2, out_m2, _ = _run_cli(["check", "meta", "--agent", "--dir", str(repo)])
    assert rc_m2 == 1
    meta_items2 = [json.loads(ln) for ln in out_m2.splitlines() if ln.strip()]
    assert any(
        rec.get("kind") == "item"
        and rec.get("rule") == "meta.invalid-log"
        and "pln001.jsonl" in rec.get("location", "")
        for rec in meta_items2
    )

    # Case 2 (aw find): withholds fallback markdown row for pln001 and reports find.incomplete-record.
    rc_f2, out_f2, err_f2 = _run_cli(["find", "plans", "--agent", "--dir", str(repo)])
    assert rc_f2 == 0 and err_f2 == ""
    find_recs2 = [json.loads(ln) for ln in out_f2.splitlines() if ln.strip()]
    assert all(
        not (r.get("kind") == "item" and r.get("id6") == "pln001") for r in find_recs2
    )
    find_sum2 = find_recs2[-1]
    assert find_sum2["kind"] == "summary"
    assert find_sum2["outcome"] == "partial"
    assert find_sum2["complete"] is False
    assert find_sum2["exit"] == 0
    assert agent_schema.validate_agent_record(find_sum2) == []
    assert any(
        d.get("rule") == "find.incomplete-record" and "pln001" in d.get("location", "")
        for d in find_sum2.get("diagnostics", [])
    )

    # Case 2 (aw ipd board): withholds fallback markdown row for pln001 and reports board.incomplete-record.
    rc_b2, out_b2, err_b2 = _run_cli(["ipd", "board", "--agent", "--dir", str(repo)])
    assert rc_b2 == 0 and err_b2 == ""
    board_rec2 = json.loads(out_b2.strip())
    assert board_rec2["kind"] == "result"
    assert board_rec2["outcome"] == "partial"
    assert board_rec2["complete"] is False
    assert board_rec2["exit"] == 0
    assert agent_schema.validate_agent_record(board_rec2) == []
    assert any(
        d.get("rule") == "board.incomplete-record" and "pln001" in d.get("location", "")
        for d in board_rec2.get("diagnostics", [])
    )
    rc_bj2, out_bj2, err_bj2 = _run_cli(["ipd", "board", "--json", "--dir", str(repo)])
    assert rc_bj2 == 0 and err_bj2 == ""
    board_json2 = json.loads(out_bj2)
    assert board_json2["status"] == "partial"
    assert board_json2["complete"] is False
    assert all("pln001" not in row["path"] for row in board_json2["data"]["plans"])

    # Case 3 (aw find): non-UTF-8 markdown paired with corrupt meta/pln001.jsonl plus an unindexed
    # non-UTF-8 plan (no meta/pln002.jsonl) -> no UnicodeDecodeError crash, each reported once.
    plan_p.write_bytes(b"\xff\xfe\x00\x00unparseable-record")
    unindexed_bad = plan_p.parent / "20261101-cset-02-pln002-unindexed-bad.ipd.md"
    unindexed_bad.write_bytes(b"\xff\xfe\x00\x00unindexed-bad-plan")
    rc_f3, out_f3, err_f3 = _run_cli(["find", "plans", "--agent", "--dir", str(repo)])
    assert rc_f3 == 0 and err_f3 == ""
    find_recs3 = [json.loads(ln) for ln in out_f3.splitlines() if ln.strip()]
    assert [r for r in find_recs3 if r.get("kind") == "item"] == []
    find_sum3 = find_recs3[-1]
    assert find_sum3["kind"] == "summary"
    assert find_sum3["outcome"] == "partial"
    assert find_sum3["complete"] is False
    assert find_sum3["exit"] == 0
    assert agent_schema.validate_agent_record(find_sum3) == []
    diags3 = find_sum3.get("diagnostics", [])
    assert len(diags3) == 2
    assert all(d.get("rule") == "find.unreadable-record" for d in diags3)
    assert any("pln001" in d.get("location", "") for d in diags3)
    assert any("pln002" in d.get("location", "") for d in diags3)

    # Case 3 (aw ipd board): corrupt meta/pln001.jsonl with non-UTF-8 plan_p plus unindexed
    # non-UTF-8 pln002 -> no crash, reports board.unreadable-record for both.
    rc_b3, out_b3, err_b3 = _run_cli(["ipd", "board", "--agent", "--dir", str(repo)])
    assert rc_b3 == 0 and err_b3 == ""
    board_rec3 = json.loads(out_b3.strip())
    assert board_rec3["kind"] == "result"
    assert board_rec3["outcome"] == "partial"
    assert board_rec3["complete"] is False
    assert board_rec3["exit"] == 0
    assert agent_schema.validate_agent_record(board_rec3) == []
    bdiags3 = board_rec3.get("diagnostics", [])
    assert len(bdiags3) == 2
    assert all(d.get("rule") == "board.unreadable-record" for d in bdiags3)
    assert any("pln001" in d.get("location", "") for d in bdiags3)
    assert any("pln002" in d.get("location", "") for d in bdiags3)


# --------------------------------------------------------------------------------------------------
# Companion-repository fixture (AC-18 contribution)
# --------------------------------------------------------------------------------------------------


def test_companion_fixture_find_cache_parity(tmp_path: Path) -> None:
    target = (tmp_path / "target_repo").resolve()
    companion = (tmp_path / "target_repo.aw").resolve()
    target.mkdir()
    companion.mkdir()
    _git(target, "init", "-q")
    _git(companion, "init", "-q")

    cfg_dir = target / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "preset": "public-target-private-companion",
                "records_backend": "companion",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (cfg_dir / "local.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "companion_dir": str(companion),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    ctx = meta_cli.meta_context(target)
    res = artifact_meta.create(
        "cmp001",
        "ipd",
        {
            "title": "Companion Plan",
            "status": "approved",
            "plan_role": "child",
            "set": "cmpset",
            "order": 1,
            "author": "tester",
            "priority": "medium",
            "work_kind": "chore",
            "scope_paths": "README.md",
            "item_dependencies": "none",
        },
        "# IPD: Companion Plan\n\n## Goal\n\nCompanion records lookup parity.\n",
        destination="plans/pending/20261101-cmpset-01-cmp001-companion-plan.ipd.md",
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res.get("committed") is True

    state_dir = target / ".aw" / "state"
    rc_cold, out_cold, err_cold = _run_cli(
        ["find", "plans", "cmp001", "--agent", "--dir", str(target)]
    )
    assert rc_cold == 0 and err_cold == ""
    records_cold = [json.loads(ln) for ln in out_cold.splitlines() if ln.strip()]
    assert any(
        r.get("kind") == "item" and "cmp001" in r.get("path", "") for r in records_cold
    )

    # Warm run
    rc_warm, out_warm, _ = _run_cli(
        ["find", "plans", "cmp001", "--agent", "--dir", str(target)]
    )
    assert rc_warm == 0
    assert out_warm == out_cold

    # Deleted cache run
    _delete_cache(state_dir)
    rc_del, out_del, _ = _run_cli(
        ["find", "plans", "cmp001", "--agent", "--dir", str(target)]
    )
    assert rc_del == 0
    assert out_del == out_cold

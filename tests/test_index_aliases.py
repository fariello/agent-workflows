"""Behavioral tests for the typed `aw index` spellings as aliases of `aw index rebuild` (IPD `37koj-qic33`).

Spec `45xew-rij49` 4.5 keeps `aw index plans|research|prompts` (and `aw index all`, and the legacy
`aw research index`) only as informational aliases of `aw index rebuild`. Each case builds a temp
git repository with `tests/record_builder.py`, drives `cli.main`, and asserts on exit codes, parsed
`aw.agent/v1` records, stderr, and filesystem state. No test reads production source
(GUIDING_PRINCIPLES P16).
"""

from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path
from typing import List, Tuple
from unittest.mock import patch

import pytest

from agent_workflows import agent_schema, artifact_meta, cli
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core

NOTICE_TAIL = "is an alias of `aw index rebuild`; INDEX files are no longer generated"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout


def _repo(tmp_path: Path) -> Path:
    repo = (tmp_path / "repo").resolve()
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    RecordBuilder(repo).plan(
        title="Plan al0001",
        id6="al0001",
        status="approved",
        disposition="pending",
        when="2026-11-06",
        set="alset",
        order=1,
        slug="plan-al0001",
        history=["- 2026-11-06 approved (aw set): ok"],
        body="## Goal\n\nBody.",
    )
    RecordBuilder(repo).prompt(
        id6="al0002",
        prompt_kind="research",
        set="alset",
        order=1,
        status="pending",
        disposition="pending",
        when="2026-07-01",
        slug="prompt",
        body="Prompt body.\n",
    )
    RecordBuilder(repo).research(
        id6="al0003",
        when="2026-07-01",
        set="alset",
        order=1,
        status="active",
        slug="notes",
        topic=["test"],
        body="# Research notes\n\nResearch body.\n",
    )
    _git(repo, "add", "-A")
    _git(
        repo,
        "-c",
        "user.email=t@example.invalid",
        "-c",
        "user.name=t",
        "commit",
        "-q",
        "-m",
        "init",
    )
    return repo


def _run(repo: Path, argv: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdout", out), patch("sys.stderr", err):
        rc = cli.main(argv + ["--dir", str(repo)])
    return rc, out.getvalue(), err.getvalue()


def _record(out: str) -> dict:
    lines = [line for line in out.splitlines() if line.strip()]
    assert len(lines) == 1, f"expected exactly one agent record, got {out!r}"
    rec = json.loads(lines[0])
    assert agent_schema.validate_agent_record(rec) == []
    return rec


def _index_files(repo: Path) -> List[str]:
    return sorted(
        p.relative_to(repo).as_posix()
        for p in repo.rglob("INDEX.*")
        if p.is_file() and p.name.startswith("INDEX.")
    )


def _assert_alias(repo: Path, argv: List[str], spelling: str) -> None:
    before = _git(repo, "status", "--porcelain", "--ignored")
    assert _index_files(repo) == []

    rc, out, _ = _run(repo, argv + ["--agent"])
    rec = _record(out)
    assert rc == 0 and rec["exit"] == 0 and rec["outcome"] == "ok"
    assert rec["cmd"] == "index rebuild"
    assert {"location": spelling, "rule": "index-alias"} in rec["diagnostics"]
    assert rec["findings_by_severity"]["info"] >= 1
    assert rec["findings_by_severity"]["error"] == 0

    rc_j, out_j, _ = _run(repo, argv + ["--json"])
    doc = json.loads(out_j)
    notices = [d for d in doc["diagnostics"] if d["rule"] == "index-alias"]
    assert rc_j == 0 and len(notices) == 1
    assert notices[0]["severity"] == "info"
    assert notices[0]["detail"] == f"`{spelling}` {NOTICE_TAIL}"

    rc_h, out_h, err_h = _run(repo, argv)
    assert rc_h == 0
    assert err_h.count(NOTICE_TAIL) == 1
    assert f"`{spelling}` {NOTICE_TAIL}" in err_h
    assert NOTICE_TAIL not in out_h

    assert _index_files(repo) == []
    after = _git(repo, "status", "--porcelain", "--ignored")
    # The only ignored entry is the gitignored cache root, before and after.
    assert after.replace("!! .aw/state/\n", "") == before.replace("!! .aw/state/\n", "")
    assert _git(repo, "status", "--porcelain") == ""
    assert (repo / ".aw" / "state" / "index.db").is_file()


def test_index_plans_is_an_alias(tmp_path: Path) -> None:
    _assert_alias(_repo(tmp_path), ["index", "plans"], "aw index plans")


def test_index_research_is_an_alias(tmp_path: Path) -> None:
    _assert_alias(_repo(tmp_path), ["index", "research"], "aw index research")


def test_index_prompts_is_an_alias(tmp_path: Path) -> None:
    _assert_alias(_repo(tmp_path), ["index", "prompts"], "aw index prompts")


def test_index_all_is_one_alias_with_one_notice(tmp_path: Path) -> None:
    _assert_alias(_repo(tmp_path), ["index", "all"], "aw index all")


def test_research_index_is_an_alias(tmp_path: Path) -> None:
    _assert_alias(_repo(tmp_path), ["research", "index"], "aw research index")


def test_limit_is_accepted_and_ignored(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _assert_alias(repo, ["index", "plans", "--limit", "3"], "aw index plans")
    _assert_alias(repo, ["research", "index", "--limit", "3"], "aw research index")


def test_check_runs_content_drift_and_fails_on_dangling_citation(
    tmp_path: Path,
) -> None:
    repo = _repo(tmp_path)
    clean_rc, clean_out, clean_err = _run(
        repo, ["index", "plans", "--check", "--agent"]
    )
    clean = _record(clean_out)
    assert clean_rc == 0 and clean["exit"] == 0 and clean["outcome"] == "conforms"
    assert clean["findings_by_severity"]["error"] == 0
    assert clean["findings_by_severity"]["warning"] == 0
    assert {"location": "aw index plans", "rule": "index-alias"} in clean["diagnostics"]
    assert not any(
        d["rule"].startswith("check.stale-index-") for d in clean["diagnostics"]
    )
    clean_h_rc, clean_h_out, clean_h_err = _run(repo, ["index", "plans", "--check"])
    assert clean_h_rc == 0 and clean_h_out == "plans index --check: clean\n"
    assert clean_h_err.count(NOTICE_TAIL) == 1

    (repo / "DECISIONS.md").write_text("See PLAN-zzzzzz here.\n", encoding="utf-8")
    # `dangling-citation` is registered `info`, so plant one `error`-severity companion, a
    # clustered plan whose name id disagrees with its metadata Id, to make the gate fail.
    RecordBuilder(repo).materialize(
        "ipd",
        id6="al0004",
        destination=".aw/records/plans/pending/20261106-alset-02-al9999-plan-mismatch.ipd.md",
        fields={
            "title": "Plan al0004",
            "status": "approved",
            "set": "alset",
            "order": 2,
            "created_day": "2026-11-06",
            "plan_role": "child",
            "priority": "medium",
            "work_kind": "chore",
            "scope_paths": "agent_workflows/demo.py",
            "item_dependencies": "none",
        },
        body="# IPD: Plan al0004\n\n## Goal\n\nBody.\n",
    )
    rc, out, _ = _run(repo, ["index", "plans", "--check", "--agent"])
    rec = _record(out)
    rules = [d["rule"] for d in rec["diagnostics"]]
    assert rc == 1 and rec["exit"] == 1 and rec["outcome"] == "findings"
    assert "dangling-citation" in rules
    assert "name-metadata-mismatch" in rules
    assert "index-alias" in rules
    assert not any(r.startswith("check.stale-index-") for r in rules)
    assert {"location": "DECISIONS.md:1", "rule": "dangling-citation"} in rec[
        "diagnostics"
    ]

    rc_h, out_h, _ = _run(repo, ["index", "plans", "--check"])
    assert rc_h == 1
    assert "dangling-citation: PLAN-zzzzzz" in out_h
    assert _index_files(repo) == []


def _materialize_completed_plan(repo: Path, plan_id: str) -> Path:
    """Materialize a ready log-format plan with its one E/V pair performed, so finalize accepts it."""
    from tests import support

    text = support.ready_plan_text(
        plan_id=plan_id,
        set_name="alset",
        order=5,
        scope_paths="agent_workflows/demo.py",
    )
    text = text.replace("- [ ] E-01 ", "- [x] E-01 ", 1).replace(
        "  - Execution state: pending", "  - Execution state: performed", 1
    )
    text = (
        text.replace("- [ ] V-01 validates E-01", "- [x] V-01 validates E-01", 1)
        .replace("  - Observed evidence:\n", "  - Observed evidence: done.\n", 1)
        .replace("  - Result: pending", "  - Result: pass", 1)
    )
    # Strip the dry-run mirror/banner so RecordBuilder(repo).materialize writes the real mirror + log
    body = text.split("\n---\n", 1)[1] if text.startswith("---\n") else text
    if body.startswith("\n<!-- aw-managed"):
        body = body.split("-->\n", 1)[1].lstrip("\n")
    elif body.startswith("<!-- aw-managed"):
        body = body.split("-->\n", 1)[1].lstrip("\n")
    return RecordBuilder(repo).materialize(
        "ipd",
        id6=plan_id,
        destination=f".aw/records/plans/pending/20260824-alset-05-{plan_id}-demo.ipd.md",
        fields={
            "title": "Demo",
            "status": "approved",
            "set": "alset",
            "order": 5,
            "created_day": "2026-08-24",
            "plan_role": "child",
            "priority": "medium",
            "work_kind": "chore",
            "scope_paths": "agent_workflows/demo.py",
            "item_dependencies": "none",
            "highest_e_allocated": "01",
            "author": "tester",
            "approval": "2026-08-24, recorded via aw ipd set",
            "readiness": "go-pending-approval",
        },
        body=body,
        events=[
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "review_depth": "standard",
                "reviewer": "tester",
            }
        ],
    )


def _commit(repo: Path, message: str) -> None:
    _git(repo, "add", "-A")
    _git(
        repo,
        "-c",
        "user.email=t@example.invalid",
        "-c",
        "user.name=t",
        "commit",
        "-q",
        "-m",
        message,
    )


def _find_paths(repo: Path, argv: List[str]) -> List[str]:
    rc, out, err = _run(repo, ["find", *argv, "--paths"])
    assert rc == 0, err
    return out.splitlines()


def _find_item(repo: Path, argv: List[str]) -> dict:
    rc, out, err = _run(repo, ["find", *argv, "--agent"])
    assert rc == 0, err
    items = [json.loads(line) for line in out.splitlines() if line.strip()]
    found = [i for i in items if i["kind"] == "item"]
    assert len(found) == 1, out
    return found[0]


def test_producers_write_no_index_files_and_find_sees_each_change(
    tmp_path: Path,
) -> None:
    """Spec `45xew-rij49` 4.5 / AC-26: every record producer leaves no `INDEX.*`, and `aw find` sees its change.

    Drives finalize, rename, group, research set-outcome / set-priority / mv and adopt through
    `cli.main` on one `record_builder` repository (plans `85bek-qan38`, `59qot-zuh18`, `69qes-suh15`).
    """
    from tests import support

    repo = _repo(tmp_path)
    _materialize_completed_plan(repo, "al0005")
    _commit(repo, "add a completed plan")

    # 1. aw ipd finalize.
    with support.coordinator_role():
        rc, out, err = _run(repo, ["ipd", "begin", "al0005", "--actor", "t"])
        assert rc == 0, out + err
        (repo / "agent_workflows").mkdir()
        (repo / "agent_workflows" / "demo.py").write_text("x = 1\n", encoding="utf-8")
        _commit(repo, "in-scope work")
        rc, out, err = _run(
            repo, ["ipd", "finalize", "al0005", "--actor", "t", "-m", "done", "--apply"]
        )
        assert rc == 0, out + err
    assert _index_files(repo) == []
    assert _find_paths(repo, ["plans", "al0005"]) == [
        ".aw/records/plans/executed/20260824-alset-05-al0005-demo.ipd.md"
    ]

    # 2. aw rename plans.
    rc, out, err = _run(
        repo,
        [
            "rename",
            "plans",
            "al0001",
            "--slug",
            "renamed-one",
            "--apply",
            "--no-commit",
        ],
    )
    assert rc == 0, out + err
    assert _index_files(repo) == []
    assert _find_paths(repo, ["plans", "al0001"]) == [
        ".aw/records/plans/pending/20261106-alset-01-al0001-renamed-one.ipd.md"
    ]

    # 3. aw group plans.
    rc, out, err = _run(
        repo, ["group", "plans", "al0001", "--set", "newset", "--apply", "--no-commit"]
    )
    assert rc == 0, out + err
    assert _index_files(repo) == []
    assert _find_item(repo, ["plans", "al0001"])["set"] == "newset"

    # 4. aw research set-outcome and set-priority. `aw find` resolves the doc it changed; the
    # change itself is in the file that path names.
    rc, out, err = _run(
        repo,
        [
            "research",
            "set-outcome",
            "al0003",
            "--to",
            "adopted",
            "--consumed-by",
            "al0001",
            "--apply",
        ],
    )
    assert rc == 0, out + err
    rc, out, err = _run(
        repo, ["research", "set-priority", "al0003", "--to", "high", "--apply"]
    )
    assert rc == 0, out + err
    assert _index_files(repo) == []
    (doc,) = _find_paths(repo, ["research", "al0003"])
    assert (repo / doc).is_file()
    st = artifact_meta.read(
        "al0003", project_context=artifact_meta.legacy_context(repo)
    )
    assert st.fields.get("outcome") == "adopted"
    assert st.fields.get("consumed_by") == ["al0001"]
    assert st.fields.get("priority") == "high"

    # 5. aw research mv (the research citation rewriter).
    rc, out, err = _run(
        repo, ["research", "mv", "al0003", "--slug", "renamed-notes", "--apply"]
    )
    assert rc == 0, out + err
    assert _index_files(repo) == []
    assert _find_paths(repo, ["research", "al0003"]) == [
        ".aw/records/research/20260701-alset-01-al0003-renamed-notes.research-report.md"
    ]

    # 6. aw adopt.
    inbox = repo / ".aw" / "inbox"
    inbox.mkdir(parents=True)
    src = inbox / "widget-audit-research-report.md"
    src.write_text("# Widget audit\n\nBody.\n", encoding="utf-8")
    before = set(_find_paths(repo, ["research"]))
    rc, out, err = _run(repo, ["adopt", str(src), "--apply", "--json"])
    assert rc == 0, out + err
    payload = json.loads(out)
    assert payload["data"]["index_refreshed"] is False
    assert not src.exists()
    assert _index_files(repo) == []
    added = set(_find_paths(repo, ["research"])) - before
    assert len(added) == 1
    (new_path,) = added
    assert payload["data"]["id6"] in new_path
    assert _find_paths(repo, ["research", payload["data"]["id6"]]) == [new_path]


def test_index_accepts_and_ignores_selector_flags_with_notice(tmp_path: Path) -> None:
    """Covers 13nor-yaz62 E-03 / V-03 for aw index: selector flags parse uniformly and print ignored notice."""
    repo = _repo(tmp_path)
    rc, out, err = _run(repo, ["index", "plans", "-s", "draft"])
    assert rc == 0, out + err
    assert "ignored" in err
    assert "aw find" in err

    rc_j, out_j, _ = _run(repo, ["index", "plans", "-s", "draft", "--json"])
    assert rc_j == 0, out_j
    payload = json.loads(out_j)
    diag_rules = [d.get("rule") for d in payload.get("diagnostics", [])]
    assert "index-selector-ignored" in diag_rules
    assert any("aw find" in d.get("detail", "") for d in payload.get("diagnostics", []))

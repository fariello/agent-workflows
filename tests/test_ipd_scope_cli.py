"""Behavioral regression tests for Bug 1 (scope_paths CLI + early IPD-M106) and Bug 1.3 (Path coercion)."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
from pathlib import Path

import pytest

from agent_workflows import artifact_meta as _meta
from agent_workflows import cli
from agent_workflows import ipd_lint as _lint
from agent_workflows import ipd_schema as _schema
from agent_workflows import project_context as _proj_ctx


def _init_meta_v2_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "tester@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
    )
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "reviews").mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)
    return repo


def _run_aw(repo: Path, argv: list[str]) -> tuple[int, str, str]:
    old_cwd = os.getcwd()
    old_author = os.environ.get("AW_IPD_AUTHOR")
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    try:
        os.chdir(repo)
        os.environ["AW_IPD_AUTHOR"] = "tester"
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 1
    finally:
        os.chdir(old_cwd)
        if old_author is None:
            os.environ.pop("AW_IPD_AUTHOR", None)
        else:
            os.environ["AW_IPD_AUTHOR"] = old_author
    return rc, out_buf.getvalue(), err_buf.getvalue()


def _single_plan(repo: Path) -> tuple[str, Path]:
    plans = sorted((repo / ".aw" / "records" / "plans" / "pending").glob("*.ipd.md"))
    assert len(plans) == 1, f"expected 1 plan, found {plans}"
    plan = plans[0]
    id6 = _meta.file_id6(plan)
    assert id6 is not None
    return id6, plan


def _read_scope_paths(repo: Path, id6: str) -> object:
    ctx = _meta.legacy_context(repo)
    st = _meta.read(id6, project_context=ctx)
    assert st is not None
    return (st.fields or {}).get("scope_paths")


def _fill_plan_body(plan: Path) -> None:
    text = plan.read_text(encoding="utf-8")
    text = text.replace(
        "TODO: one or two sentences on what this plan achieves and why.",
        "Implement the demo change cleanly with regression coverage.",
    )
    text = text.replace(
        "- [ ] E-01 TODO one observable action.",
        "- [ ] E-01 Update `src/app.py` to implement the behavior.",
    )
    text = text.replace(
        "  - Expected outcome: TODO observable result.",
        "  - Expected outcome: `src/app.py` returns the expected result.",
    )
    text = text.replace(
        "  - Required evidence: TODO falsifiable evidence.",
        "  - Required evidence: pasted `pytest tests/test_app.py` output showing 1 passed.",
    )
    text = text.replace(
        "### OQ-01: TODO a question",
        "None.",
    )
    text = text.replace(
        "- Blocking: no",
        "",
    )
    text = text.replace(
        "- Options: A | B",
        "",
    )
    text = text.replace(
        "- Proposed default: A",
        "",
    )
    text = text.replace(
        "TODO: approval + execution gate prose (execution contract, post-gate lifecycle move).",
        "Follow the repository execution contract and post-gate lifecycle transition.",
    )
    plan.write_text(text, encoding="utf-8")


def test_scaffold_with_and_without_scope_paths(tmp_path: Path) -> None:
    repo = _init_meta_v2_repo(tmp_path)

    # Invalid --scope-paths is refused before minting or writing anything.
    rc, out, err = _run_aw(
        repo,
        [
            "ipd",
            "scaffold",
            "--plan-role",
            "child",
            "--set",
            "demo",
            "--order",
            "1",
            "--priority",
            "medium",
            "--work-kind",
            "chore",
            "--title",
            "Bad Scope",
            "--scope-paths",
            "/etc/passwd",
            "--apply",
        ],
    )
    assert rc == 2, out + err
    assert list((repo / ".aw" / "records" / "plans" / "pending").glob("*.ipd.md")) == []

    # Valid --scope-paths writes a canonical list[str] directly to meta/<id>.jsonl.
    rc, out, err = _run_aw(
        repo,
        [
            "ipd",
            "scaffold",
            "--plan-role",
            "child",
            "--set",
            "demo",
            "--order",
            "1",
            "--priority",
            "medium",
            "--work-kind",
            "chore",
            "--title",
            "Good Scope",
            "--scope-paths",
            "src/app.py, tests/test_app.py, src/app.py",
            "--apply",
        ],
    )
    assert rc == 0, out + err
    id6, _plan = _single_plan(repo)
    assert _read_scope_paths(repo, id6) == ["src/app.py", "tests/test_app.py"]


def test_scope_verbs_and_early_m106_gate_end_to_end(tmp_path: Path) -> None:
    repo = _init_meta_v2_repo(tmp_path)

    # 1. Scaffold without --scope-paths -> initializes TODO placeholder.
    rc, out, err = _run_aw(
        repo,
        [
            "ipd",
            "scaffold",
            "--plan-role",
            "child",
            "--set",
            "demo",
            "--order",
            "1",
            "--priority",
            "medium",
            "--work-kind",
            "chore",
            "--title",
            "Demo Plan",
            "--apply",
        ],
    )
    assert rc == 0, out + err
    id6, plan = _single_plan(repo)
    _fill_plan_body(plan)

    rc, out, err = _run_aw(repo, ["ipd", "sync", str(plan), "--apply"])
    assert rc == 0, out + err
    rc, out, err = _run_aw(repo, ["ipd", "dependencies", "set", id6, "none", "--yes"])
    assert rc == 0, out + err

    # Still draft: author phase lint passes, review-finalize blocks with IPD-M106.
    res_draft = _lint.lint_file(plan, checkpoint="author")
    assert res_draft.disposition == _schema.DISPOSITION_CONFORMING, [
        d.message for d in res_draft.diagnostics
    ]
    res_revfin = _lint.lint_file(plan, checkpoint="review-finalize")
    assert any(d.code == _lint.C_SCOPE_PATHS for d in res_revfin.diagnostics), [
        d.code for d in res_revfin.diagnostics
    ]

    # 2. Moving to `to-review` while scope_paths is still the TODO placeholder is REFUSED.
    rc, out, err = _run_aw(repo, ["ipd", "set", "to-review", id6, "--yes"])
    assert rc != 0, f"expected refusal, got rc=0: {out}\n{err}"
    assert "scope set" in (out + err).lower() or "placeholder" in (out + err).lower()

    # 3. `aw ipd scope add` replaces the TODO placeholder cleanly; `add` deduplicates; `remove` works.
    rc, out, err = _run_aw(repo, ["ipd", "scope", "add", id6, "src/app.py"])
    assert rc == 0, out + err
    assert _read_scope_paths(repo, id6) == ["src/app.py"]

    rc, out, err = _run_aw(
        repo, ["ipd", "scope", "add", id6, "src/app.py", "tests/test_app.py"]
    )
    assert rc == 0, out + err
    assert _read_scope_paths(repo, id6) == ["src/app.py", "tests/test_app.py"]

    # Removing an absent path fails by default, succeeds as no-op with --if-present.
    rc, out, err = _run_aw(repo, ["ipd", "scope", "remove", id6, "src/missing.py"])
    assert rc == 2, out + err
    rc, out, err = _run_aw(
        repo, ["ipd", "scope", "remove", id6, "src/missing.py", "--if-present"]
    )
    assert rc == 0, out + err
    assert _read_scope_paths(repo, id6) == ["src/app.py", "tests/test_app.py"]

    # Removing one present path keeps the rest; refusing to leave empty.
    rc, out, err = _run_aw(repo, ["ipd", "scope", "remove", id6, "tests/test_app.py"])
    assert rc == 0, out + err
    assert _read_scope_paths(repo, id6) == ["src/app.py"]
    rc, out, err = _run_aw(repo, ["ipd", "scope", "remove", id6, "src/app.py"])
    assert rc == 2, out + err
    assert _read_scope_paths(repo, id6) == ["src/app.py"]

    # `aw ipd scope set` replaces the whole list (space- and comma-separated).
    rc, out, err = _run_aw(
        repo, ["ipd", "scope", "set", id6, "src/app.py,tests/test_app.py"]
    )
    assert rc == 0, out + err
    assert _read_scope_paths(repo, id6) == ["src/app.py", "tests/test_app.py"]

    # 4. Now `to-review`, review-finalize lint, review recording, approval, and pre-execution all pass!
    rc, out, err = _run_aw(repo, ["ipd", "set", "to-review", id6, "--yes"])
    assert rc == 0, out + err
    res_to_review = _lint.lint_file(plan, checkpoint="author")
    assert not any(d.code == _lint.C_SCOPE_PATHS for d in res_to_review.diagnostics)

    rc, out, err = _run_aw(
        repo,
        [
            "meta",
            "log-review",
            id6,
            "--round",
            "1",
            "--kind",
            "gate",
            "--verdict",
            "APPROVE",
            "--readiness",
            "go-pending-approval",
            "--review-depth",
            "standard",
            "--reviewer",
            "tester",
        ],
    )
    assert rc == 0, out + err

    rc, out, err = _run_aw(repo, ["ipd", "set", "reviewed", id6, "--yes"])
    assert rc == 0, out + err

    rc, out, err = _run_aw(
        repo,
        [
            "ipd",
            "set",
            "approved",
            id6,
            "--by-human",
            "--message",
            "approved for demo",
            "--yes",
        ],
    )
    assert rc == 0, out + err

    res_pre_exec = _lint.lint_file(plan, checkpoint="pre-execution")
    assert not any(d.code == _lint.C_SCOPE_PATHS for d in res_pre_exec.diagnostics), [
        d.message for d in res_pre_exec.diagnostics
    ]
    assert res_pre_exec.disposition == _schema.DISPOSITION_CONFORMING, [
        d.message for d in res_pre_exec.diagnostics
    ]


def test_ipd_set_scope_paths_flag_unblocks_to_review_in_one_call(
    tmp_path: Path,
) -> None:
    repo = _init_meta_v2_repo(tmp_path)
    rc, out, err = _run_aw(
        repo,
        [
            "ipd",
            "scaffold",
            "--plan-role",
            "child",
            "--set",
            "demo",
            "--order",
            "1",
            "--priority",
            "medium",
            "--work-kind",
            "chore",
            "--title",
            "Inline Flag Plan",
            "--apply",
        ],
    )
    assert rc == 0, out + err
    id6, plan = _single_plan(repo)
    _fill_plan_body(plan)

    rc, out, err = _run_aw(
        repo,
        [
            "ipd",
            "set",
            "to-review",
            id6,
            "--scope-paths",
            "src/a.py, tests/test_a.py",
            "--yes",
        ],
    )
    assert rc == 0, out + err
    assert _read_scope_paths(repo, id6) == ["src/a.py", "tests/test_a.py"]

    # Same-status no-op transition with --scope-paths persists the updated list.
    rc, out, err = _run_aw(
        repo,
        [
            "ipd",
            "set",
            "to-review",
            id6,
            "--scope-paths",
            "src/a.py, src/b.py, tests/test_a.py",
            "--yes",
        ],
    )
    assert rc == 0, out + err
    assert _read_scope_paths(repo, id6) == ["src/a.py", "src/b.py", "tests/test_a.py"]


def test_lint_blocks_todo_scope_placeholder_at_to_review_and_reviewed(
    tmp_path: Path,
) -> None:
    repo = _init_meta_v2_repo(tmp_path)
    rc, out, err = _run_aw(
        repo,
        [
            "ipd",
            "scaffold",
            "--plan-role",
            "child",
            "--set",
            "demo",
            "--order",
            "1",
            "--priority",
            "medium",
            "--work-kind",
            "chore",
            "--title",
            "Legacy To-Review Placeholder",
            "--apply",
        ],
    )
    assert rc == 0, out + err
    id6, plan = _single_plan(repo)
    _fill_plan_body(plan)
    # Force a pre-existing to-review status with the TODO placeholder still in the log.
    ctx = _meta.legacy_context(repo)
    _meta.append(
        id6,
        [
            {
                "op": "transition",
                "from": "draft",
                "to": "to-review",
                "message": "pre-fix transition",
            }
        ],
        project_context=ctx,
        actor={"tool": "tester"},
    )
    res = _lint.lint_file(plan, checkpoint="author")
    assert any(d.code == _lint.C_SCOPE_PATHS for d in res.diagnostics), [
        d.code for d in res.diagnostics
    ]

    # Even if a plan reached `reviewed` with a passing review record, `aw ipd set approved`
    # must refuse while `scope_paths` is still the scaffold TODO placeholder.
    rc, out, err = _run_aw(
        repo,
        [
            "meta",
            "log-review",
            id6,
            "--round",
            "1",
            "--kind",
            "gate",
            "--verdict",
            "APPROVE",
            "--readiness",
            "go-pending-approval",
            "--review-depth",
            "standard",
            "--reviewer",
            "tester",
        ],
    )
    assert rc == 0, out + err
    _meta.append(
        id6,
        [
            {
                "op": "transition",
                "from": "to-review",
                "to": "reviewed",
                "message": "pre-fix reviewed",
            }
        ],
        project_context=ctx,
        actor={"tool": "tester"},
    )
    rc, out, err = _run_aw(
        repo,
        [
            "ipd",
            "set",
            "approved",
            id6,
            "--by-human",
            "--message",
            "try approve",
            "--yes",
        ],
    )
    assert rc != 0, f"expected approval refusal for TODO scope_paths: {out}\n{err}"
    assert "scope set" in (out + err).lower() or "placeholder" in (out + err).lower()


def test_project_context_accepts_pathlib_path(tmp_path: Path) -> None:
    repo = _init_meta_v2_repo(tmp_path)
    # Bug 1.3: passing pathlib.Path must not raise TypeError in _check_path_security.
    checked = _proj_ctx._check_path_security(repo, "target_repo")
    assert Path(checked).resolve() == repo.resolve()

    with pytest.raises(_proj_ctx.PathSecurityError):
        _proj_ctx._check_path_security(Path("foo/../bar"), "target_repo")

    ctx = _proj_ctx.resolve_project_context(target_repo=repo)
    assert Path(ctx.target_repo).resolve() == repo.resolve()

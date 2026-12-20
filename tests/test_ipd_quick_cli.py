"""Behavioral CLI tests for `aw ipd quick` and its `aw ipd scaffold --quick` alias.

Plan `39zuj-qah75` (Set `quickpipe`, Order 02), spec `96kuv-bif43` Section 7.1. Every test drives the
real CLI entry point (`cli.main`) against a fixture repository and asserts on exit codes, printed
output, and the files and metadata logs actually written. Test names carry the `-k` selectors the
plan's validation items use: `authoring`, `order`, and `gate`.
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import pytest

from agent_workflows import agent_schema, cli
from agent_workflows import artifact_meta as _meta
from agent_workflows.migrations import chain as _chain
from tests.record_builder import RecordBuilder


# --------------------------------------------------------------------------------------
# Fixtures and helpers
# --------------------------------------------------------------------------------------


def _repo(tmp_path: Path, excluded_paths: Optional[Sequence[str]] = None) -> Path:
    """A schema-2 fixture repository with no backlog items and no release records."""
    root = (tmp_path / "repo").resolve()
    root.mkdir(parents=True)
    _chain.write_metadata_schema(root, 2)
    if excluded_paths is not None:
        cfg_path = root / ".aw" / "config" / "project.json"
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        data["quickpipe"] = {"excluded_paths": list(excluded_paths)}
        cfg_path.write_text(json.dumps(data), encoding="utf-8")
    (root / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    return root


def _run(argv: List[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else 2
    return rc, out.getvalue(), err.getvalue()


def _quick(
    root: Path,
    *extra: str,
    verb: Sequence[str] = ("ipd", "quick"),
    scope: Optional[str] = "agent_workflows/cli.py",
    work_kind: str = "chore",
    title: str = "Fix typo in CLI help",
    set_name: str = "clihelp",
    apply: bool = True,
) -> tuple[int, str, str]:
    argv = [
        *verb,
        "--dir",
        str(root),
        "--title",
        title,
        "--set",
        set_name,
        "--work-kind",
        work_kind,
        "--priority",
        "low",
        "--author",
        "test",
    ]
    if scope is not None:
        argv += ["--scope", scope]
    argv += list(extra)
    if apply:
        argv.append("--apply")
    return _run(argv)


def _pending_plans(root: Path) -> List[Path]:
    return sorted((root / ".aw" / "records" / "plans" / "pending").glob("*.ipd.md"))


def _meta_logs(root: Path) -> List[Path]:
    meta_dir = root / ".aw" / "records" / "meta"
    return sorted(meta_dir.glob("*.jsonl")) if meta_dir.is_dir() else []


def _fields(root: Path, plan: Path) -> Dict[str, Any]:
    id6 = plan.name.split("-")[3]
    state = _meta.read(id6, project_context=_meta.legacy_context(root))
    return dict(state.fields)


def _only_plan_fields(root: Path) -> Dict[str, Any]:
    plans = _pending_plans(root)
    assert len(plans) == 1, plans
    return _fields(root, plans[0])


def _assert_nothing_written(root: Path) -> None:
    assert _pending_plans(root) == []
    assert _meta_logs(root) == []


def _planned_release(root: Path, id6: str = "rl1001") -> None:
    RecordBuilder(root).release(id6=id6, version="9.9.9", status="planned")


# --------------------------------------------------------------------------------------
# Creation (AC-01), dry run, and machine output attribution
# --------------------------------------------------------------------------------------


def test_authoring_quick_creates_pending_child_draft_plan(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    assert not (root / ".aw" / "records" / "backlog").exists()
    rc, out, err = _quick(root)
    assert rc == 0, out + err
    plans = _pending_plans(root)
    assert len(plans) == 1
    fields = _fields(root, plans[0])
    assert fields["plan_role"] == "child"
    assert fields["pipeline"] == "quick"
    assert fields["status"] == "draft"
    assert fields["scope_paths"] == ["agent_workflows/cli.py"]
    assert fields["order"] == 1
    assert fields["set"] == "clihelp"
    assert fields.get("from_backlog") is None
    assert fields.get("blocks_release") is None
    assert fields.get("approval") is None
    # The full conformant skeleton is kept: the E/V checklists and the gate section are present.
    text = plans[0].read_text(encoding="utf-8")
    assert "- [ ] E-01" in text
    assert "- [ ] V-01" in text
    assert "## Approval and execution gate" in text
    assert "status: approved" not in text

    lrc, lout, lerr = _run(["ipd", "lint", "--phase", "author", str(plans[0])])
    assert lrc == 0, lout + lerr
    assert "error" not in (lout + lerr).lower()


def test_authoring_quick_dry_run_writes_nothing(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    rc, out, err = _quick(root, apply=False)
    assert rc == 0, out + err
    assert "would write" in out
    _assert_nothing_written(root)


@pytest.mark.parametrize("mode", ["--agent", "--json"])
def test_authoring_quick_machine_output_reports_ipd_quick(
    tmp_path: Path, mode: str
) -> None:
    root = _repo(tmp_path)
    rc, out, err = _quick(root, mode)
    assert rc == 0, out + err
    if mode == "--agent":
        lines = [ln for ln in out.splitlines() if ln.strip()]
        assert len(lines) == 1
        rec = json.loads(lines[0])
        assert agent_schema.validate_agent_record(rec) == []
        assert rec["cmd"] == "ipd quick"
        assert rec["outcome"] == "clean"
    else:
        data = json.loads(out)
        assert data["command"] == "ipd quick"
        assert data["status"] == "clean"
    # The metadata log attributes the creation to the quick verb.
    log = _meta_logs(root)[0]
    first = json.loads(log.read_text(encoding="utf-8").splitlines()[0])
    assert first["actor"] == {"tool": "aw ipd quick"}


@pytest.mark.core
def test_authoring_quick_refusal_record_reports_ipd_quick(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    rc, out, err = _quick(root, "--agent", scope="docs/x.spec.md")
    assert rc == 2
    rec = json.loads([ln for ln in out.splitlines() if ln.strip()][-1])
    assert agent_schema.validate_agent_record(rec) == []
    assert rec["cmd"] == "ipd quick"
    assert rec["outcome"] == "cannot-run"
    assert rec["next"] == "aw ipd quick --help"
    assert "docs/x.spec.md" in err
    _assert_nothing_written(root)


# --------------------------------------------------------------------------------------
# Alias parity and Order auto-assignment
# --------------------------------------------------------------------------------------


def test_authoring_scaffold_quick_alias_matches_quick(tmp_path: Path) -> None:
    root_q = _repo(tmp_path / "q")
    root_s = _repo(tmp_path / "s")
    rc_q, out_q, err_q = _quick(root_q)
    rc_s, out_s, err_s = _quick(root_s, "--quick", verb=("ipd", "scaffold"))
    assert rc_q == 0, out_q + err_q
    assert rc_s == 0, out_s + err_s
    fq = _only_plan_fields(root_q)
    fs = _only_plan_fields(root_s)
    for key in ("plan_role", "pipeline", "status", "scope_paths", "order", "set"):
        assert fq[key] == fs[key], key
    assert fs["pipeline"] == "quick"
    assert fs["plan_role"] == "child"


def test_order_auto_assigns_next_free_child_order(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    assert _quick(root, title="First change")[0] == 0
    assert _quick(root, title="Second change")[0] == 0
    rc, out, err = _quick(root, title="Third change")
    assert rc == 0, out + err
    orders = sorted(_fields(root, p)["order"] for p in _pending_plans(root))
    assert orders == [1, 2, 3]


def test_order_auto_assignment_counts_every_disposition_and_fills_gaps(
    tmp_path: Path,
) -> None:
    root = _repo(tmp_path)
    rb = RecordBuilder(root)
    rb.plan(id6="aaa111", set_name="clihelp", order=1, title="one")
    rb.plan(
        id6="bbb222",
        set_name="clihelp",
        order=2,
        title="two",
        status="executed",
        disposition="executed",
    )
    rb.plan(id6="ccc333", set_name="clihelp", order=4, title="four")
    rc, out, err = _quick(root, "--quick", verb=("ipd", "scaffold"))
    assert rc == 0, out + err
    new = [p for p in _pending_plans(root) if "-03-" in p.name]
    assert len(new) == 1, [p.name for p in _pending_plans(root)]
    assert _fields(root, new[0])["order"] == 3


def test_order_explicit_value_is_used(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    rc, out, err = _quick(root, "--order", "7")
    assert rc == 0, out + err
    assert _only_plan_fields(root)["order"] == 7


@pytest.mark.core
def test_order_quick_refuses_child_order_zero(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    rc, out, err = _quick(root, "--order", "0")
    assert rc == 2
    assert "child Order must be >= 1" in out
    _assert_nothing_written(root)


# --------------------------------------------------------------------------------------
# Quick-only refusals and preserved non-quick refusals
# --------------------------------------------------------------------------------------


@pytest.mark.core
@pytest.mark.parametrize(
    "extra, needle",
    [
        (("--kind", "orchestrator"), "rule 1"),
        (("--attended", "required"), "rule 3"),
        (("--main-checkout", "required"), "--main-checkout cannot be combined"),
    ],
    ids=["orchestrator", "attended", "main-checkout"],
)
def test_authoring_scaffold_quick_refuses_non_quick_shapes(
    tmp_path: Path, extra: tuple, needle: str
) -> None:
    root = _repo(tmp_path)
    rc, out, err = _quick(root, "--quick", *extra, verb=("ipd", "scaffold"))
    assert rc == 2
    assert needle in out
    _assert_nothing_written(root)


@pytest.mark.core
def test_authoring_quick_refuses_missing_scope(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    rc, out, err = _quick(root, scope=None)
    assert rc == 2
    assert "rule 6" in out
    _assert_nothing_written(root)


@pytest.mark.core
@pytest.mark.parametrize("missing", ["--priority", "--work-kind"])
def test_authoring_quick_requires_priority_and_work_kind(
    tmp_path: Path, missing: str
) -> None:
    root = _repo(tmp_path)
    argv = [
        "ipd",
        "quick",
        "--dir",
        str(root),
        "--title",
        "T",
        "--set",
        "clihelp",
        "--author",
        "test",
        "--scope",
        "a.py",
        "--apply",
    ]
    argv += ["--work-kind", "chore"] if missing == "--priority" else []
    argv += ["--priority", "low"] if missing == "--work-kind" else []
    rc, out, err = _run(argv)
    assert rc == 2
    assert missing in out
    _assert_nothing_written(root)


@pytest.mark.core
@pytest.mark.parametrize(
    "omit, needle",
    [("--order", "--order is required"), ("--kind", "--plan-role must be")],
)
def test_authoring_non_quick_scaffold_keeps_required_refusals(
    tmp_path: Path, omit: str, needle: str
) -> None:
    root = _repo(tmp_path)
    argv = [
        "ipd",
        "scaffold",
        "--dir",
        str(root),
        "--title",
        "T",
        "--set",
        "demo",
        "--author",
        "test",
        "--priority",
        "low",
        "--work-kind",
        "chore",
        "--apply",
    ]
    if omit != "--order":
        argv += ["--order", "1"]
    if omit != "--kind":
        argv += ["--kind", "child"]
    rc, out, err = _run(argv)
    assert rc == 2
    assert needle in out
    _assert_nothing_written(root)


def test_authoring_non_quick_scaffold_writes_no_pipeline(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    rc, out, err = _run(
        [
            "ipd",
            "scaffold",
            "--dir",
            str(root),
            "--kind",
            "child",
            "--order",
            "1",
            "--title",
            "T",
            "--set",
            "demo",
            "--author",
            "test",
            "--priority",
            "low",
            "--work-kind",
            "bug",
            "--apply",
        ]
    )
    assert rc == 0, out + err
    fields = _only_plan_fields(root)
    assert fields.get("pipeline") is None
    # Non-quick scaffold keeps its pre-existing behavior: no release-gate defaulting.
    assert fields.get("blocks_release") is None
    assert "not defaulting" not in out + err


# --------------------------------------------------------------------------------------
# Creation-time admission refusals (AC-02), one per rule
# --------------------------------------------------------------------------------------

_EXCLUDED = ("agent_workflows/commit_lock.py", "agent_workflows/guarded/")


@pytest.mark.core
@pytest.mark.parametrize(
    "scope, rule, path",
    [
        ("docs/demo.spec.md", "rule 4", "docs/demo.spec.md"),
        ("agent_workflows/commit_lock.py", "rule 5", "agent_workflows/commit_lock.py"),
        ("agent_workflows/guarded/deep/x.py", "rule 5", "agent_workflows/guarded/"),
        ("a.py,b.py,c.py,d.py", "rule 8", "4 distinct paths"),
        ("src/*.py", "rule 8", "src/*.py"),
        ("src/a?.py", "rule 8", "src/a?.py"),
        ("src/[ab].py", "rule 8", "src/[ab].py"),
        ("src/a].py", "rule 8", "src/a].py"),
        (":(glob)src/x.py", "rule 8", ":(glob)src/x.py"),
        ("", "rule 6", "scope_paths is missing or empty"),
        ("TODO (fill in)", "rule 6", "TODO placeholder"),
        ("grandfathered", "rule 6", "grandfathered"),
    ],
    ids=[
        "spec-file",
        "excluded-exact",
        "excluded-dir-prefix",
        "four-entries",
        "glob-star",
        "glob-question",
        "glob-bracket",
        "glob-close-bracket",
        "pathspec-magic",
        "empty",
        "todo",
        "grandfathered",
    ],
)
def test_authoring_quick_admission_refusal(
    tmp_path: Path, scope: str, rule: str, path: str
) -> None:
    root = _repo(tmp_path, excluded_paths=_EXCLUDED)
    rc, out, err = _quick(root, scope=scope)
    assert rc == 2, out + err
    assert "quick pipeline admission refused" in out
    assert rule in out
    assert path in out
    assert "no file written" in out
    _assert_nothing_written(root)


@pytest.mark.core
def test_authoring_quick_admission_reports_every_violation(tmp_path: Path) -> None:
    root = _repo(tmp_path, excluded_paths=_EXCLUDED)
    rc, out, err = _quick(root, scope="x.spec.md,agent_workflows/commit_lock.py,b/*")
    assert rc == 2
    for needle in ("rule 4", "x.spec.md", "rule 5", "commit_lock.py", "rule 8", "b/*"):
        assert needle in out, needle
    _assert_nothing_written(root)


def test_authoring_quick_admits_three_literal_paths(tmp_path: Path) -> None:
    root = _repo(tmp_path, excluded_paths=_EXCLUDED)
    rc, out, err = _quick(root, scope="a.py, b.py, agent_workflows/other.py")
    assert rc == 0, out + err
    assert _only_plan_fields(root)["scope_paths"] == [
        "a.py",
        "b.py",
        "agent_workflows/other.py",
    ]


# --------------------------------------------------------------------------------------
# Release-gate defaulting (AC-08) and the no-approval guarantee (AC-05)
# --------------------------------------------------------------------------------------


def test_gate_bug_with_planned_release_defaults_next(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _planned_release(root)
    rc, out, err = _quick(root, work_kind="bug")
    assert rc == 0, out + err
    assert _only_plan_fields(root)["blocks_release"] == "next"
    assert "defaulted - Blocks-Release: next" in out


def test_gate_bug_without_planned_release_is_ungated_with_notice(
    tmp_path: Path,
) -> None:
    root = _repo(tmp_path)
    rc, out, err = _quick(root, work_kind="bug")
    assert rc == 0, out + err
    assert _only_plan_fields(root).get("blocks_release") is None
    assert "not defaulting - Blocks-Release:" in out


def test_gate_notice_goes_to_stderr_under_agent(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    rc, out, err = _quick(root, "--agent", work_kind="bug")
    assert rc == 0, out + err
    assert "not defaulting - Blocks-Release:" in err
    lines = [ln for ln in out.splitlines() if ln.strip()]
    assert len(lines) == 1
    assert json.loads(lines[0])["cmd"] == "ipd quick"


def test_gate_bug_with_dash_opt_out_writes_no_gate(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _planned_release(root)
    rc, out, err = _quick(root, "--blocks-release", "-", work_kind="bug")
    assert rc == 0, out + err
    assert _only_plan_fields(root).get("blocks_release") is None
    assert "defaulted" not in out


def test_gate_explicit_valid_release_is_written(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _planned_release(root, id6="rl1001")
    rc, out, err = _quick(root, "--blocks-release", "rl1001", work_kind="chore")
    assert rc == 0, out + err
    assert _only_plan_fields(root)["blocks_release"] == "rl1001"


@pytest.mark.core
@pytest.mark.parametrize("verb", [("ipd", "quick"), ("ipd", "scaffold")])
def test_gate_explicit_unresolved_release_refuses(tmp_path: Path, verb: tuple) -> None:
    root = _repo(tmp_path)
    extra = ["--blocks-release", "zz99zz"]
    if verb == ("ipd", "scaffold"):
        extra += ["--kind", "child", "--order", "1"]
    rc, out, err = _quick(root, *extra, verb=verb, work_kind="bug")
    assert rc == 2
    assert "'zz99zz' does not resolve to a release record" in out
    _assert_nothing_written(root)


def test_gate_non_bug_kind_writes_no_gate(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _planned_release(root)
    rc, out, err = _quick(root, work_kind="feature")
    assert rc == 0, out + err
    assert _only_plan_fields(root).get("blocks_release") is None
    assert "Blocks-Release" not in out


def test_gate_no_quick_creation_path_writes_approved(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _planned_release(root)
    assert _quick(root, title="A", work_kind="bug")[0] == 0
    assert _quick(root, "--quick", title="B", verb=("ipd", "scaffold"))[0] == 0
    assert _quick(root, "--blocks-release", "-", title="C", work_kind="bug")[0] == 0
    plans = _pending_plans(root)
    assert len(plans) == 3
    for plan in plans:
        fields = _fields(root, plan)
        assert fields["status"] == "draft"
        assert fields.get("approval") is None
        assert "status: approved" not in plan.read_text(encoding="utf-8")
    for log in _meta_logs(root):
        if log.stem == "rl1001":
            continue
        for line in log.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            assert event.get("fields", {}).get("status") != "approved"
            assert event.get("fields", {}).get("approval") is None

"""Characterization tests for research metadata writers (IPD 53hos-rir27 E-03).

Pins post-cutover log-format behavior of `aw research mv`, `aw research set-assign`,
`aw archive research`, and `aw research promote` using isolated `tmp_path` git
repositories and the real CLI entry points.
"""

from __future__ import annotations

import io
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Optional

import pytest

from agent_workflows import artifact_meta as _meta
from agent_workflows import cli, research_index as _ridx

pytestmark = pytest.mark.core


def _init_repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True
    )
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=root, check=True)
    (root / ".aw" / "records" / "research").mkdir(parents=True)
    return root


def _seed_doc(
    repo_root: Path,
    filename: str,
    *,
    id6: str,
    created: str = "20260701",
    set_id: str = "charset",
    order: Optional[str] = "03",
    topic: Optional[list[str]] = None,
    model: Optional[str] = "",
    kind: str = "notes",
    status: Optional[str] = None,
    outcome: str = "none-yet",
    summary: str = "Characterization fixture",
    consumed_by: Optional[list[str]] = None,
    body: str = "\n## Notes\nOriginal body line.\nmodel: untouched\nstatus: untouched\n",
) -> Path:
    rdir = repo_root / ".aw" / "records" / "research"
    rdir.mkdir(parents=True, exist_ok=True)
    fields: dict[str, Any] = {
        "created": created,
        "set": set_id,
        "topic": ["demo"] if topic is None else list(topic),
        "research_kind": kind,
        "outcome": outcome,
        "summary": summary,
        "consumed_by": [] if consumed_by is None else list(consumed_by),
    }
    if order is not None:
        fields["order"] = int(order)
    if model:
        fields["model"] = model
    if status:
        fields["status"] = status
    ctx = _meta.legacy_context(repo_root)
    res = _meta.create(
        id6,
        "research",
        fields,
        body.lstrip("\n"),
        destination=f"research/{filename}",
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res.get("committed"), f"create failed for {id6}: {res!r}"
    path = rdir / filename
    subprocess.run(["git", "add", ".aw/records"], cwd=repo_root, check=True)
    subprocess.run(
        ["git", "commit", "-qm", f"seed {filename}"], cwd=repo_root, check=True
    )
    return path


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with redirect_stdout(out_buf), redirect_stderr(err_buf):
        rc = cli.main(argv)
    return rc, out_buf.getvalue(), err_buf.getvalue()


def _find_by_id6(repo_root: Path, id6: str) -> Path:
    matches = [
        p
        for p in (repo_root / ".aw" / "records" / "research").rglob(f"*{id6}*.md")
        if p.is_file()
    ]
    assert len(matches) == 1, f"Expected 1 file for {id6}, found {matches}"
    return matches[0]


def _body_after_mirror(text: str) -> str:
    return text.partition("## Notes")[2]


def test_e03_1_archive_and_promote_without_status_insert_directly_after_kind(
    tmp_path: Path,
) -> None:
    """E-03 (1): archiving or promoting a status-less doc moves it, sets mirror+log status, and preserves body."""
    root = _init_repo(tmp_path)
    src_arch = _seed_doc(
        root,
        "20260701-charset-01-ch0001-no-status-arch.notes.md",
        id6="ch0001",
        order="01",
        kind="notes",
        status=None,
    )
    before_body = _body_after_mirror(src_arch.read_text(encoding="utf-8"))

    rc, out, err = _run_cli(
        ["archive", "research", "ch0001", "--apply", "--dir", str(root)]
    )
    assert rc == 0, f"archive failed: {out}\n{err}"

    dst_arch = _find_by_id6(root, "ch0001")
    assert "archive/202607" in dst_arch.as_posix()
    after_arch_text = dst_arch.read_text(encoding="utf-8")
    assert "status: archive" in after_arch_text.split("---", 2)[1]
    assert _body_after_mirror(after_arch_text) == before_body
    assert "## Workflow history" not in after_arch_text
    st_arch = _meta.read("ch0001", project_context=_meta.legacy_context(root))
    assert st_arch.status == "archive"

    src_prom = _seed_doc(
        root,
        "20260701-charset-02-ch0002-no-status-prom.research-prompt.md",
        id6="ch0002",
        order="02",
        kind="research-prompt",
        status=None,
    )
    before_prom_body = _body_after_mirror(src_prom.read_text(encoding="utf-8"))

    rc2, out2, err2 = _run_cli(
        [
            "research",
            "promote",
            "ch0002",
            "--to",
            "reference",
            "--apply",
            "--dir",
            str(root),
        ]
    )
    assert rc2 == 0, f"promote failed: {out2}\n{err2}"

    dst_prom = _find_by_id6(root, "ch0002")
    assert "reference/202607" in dst_prom.as_posix()
    after_prom_text = dst_prom.read_text(encoding="utf-8")
    assert "status: reference" in after_prom_text.split("---", 2)[1]
    assert _body_after_mirror(after_prom_text) == before_prom_body
    assert "## Workflow history" not in after_prom_text
    st_prom = _meta.read("ch0002", project_context=_meta.legacy_context(root))
    assert st_prom.status == "reference"


def test_e03_2_archive_and_promote_rewrite_existing_and_empty_status_in_place(
    tmp_path: Path,
) -> None:
    """E-03 (2): promoting or archiving updates mirror and log status while leaving body untouched."""
    root = _init_repo(tmp_path)
    src_pop = _seed_doc(
        root,
        "20260701-charset-01-ch0003-has-status.notes.md",
        id6="ch0003",
        order="01",
        status="todo",
    )
    before_pop_body = _body_after_mirror(src_pop.read_text(encoding="utf-8"))

    rc, out, err = _run_cli(
        [
            "research",
            "promote",
            "ch0003",
            "--to",
            "reference",
            "--apply",
            "--dir",
            str(root),
        ]
    )
    assert rc == 0, f"promote failed: {out}\n{err}"

    dst_pop = _find_by_id6(root, "ch0003")
    after_pop_text = dst_pop.read_text(encoding="utf-8")
    assert "status: reference" in after_pop_text.split("---", 2)[1]
    assert _body_after_mirror(after_pop_text) == before_pop_body
    assert (
        _meta.read("ch0003", project_context=_meta.legacy_context(root)).status
        == "reference"
    )

    src_empty = _seed_doc(
        root,
        "20260701-charset-02-ch0004-empty-status.notes.md",
        id6="ch0004",
        order="02",
        status=None,
    )
    before_empty_body = _body_after_mirror(src_empty.read_text(encoding="utf-8"))

    rc2, out2, err2 = _run_cli(
        ["archive", "research", "ch0004", "--apply", "--dir", str(root)]
    )
    assert rc2 == 0, f"archive failed: {out2}\n{err2}"

    dst_empty = _find_by_id6(root, "ch0004")
    after_empty_text = dst_empty.read_text(encoding="utf-8")
    assert "status: archive" in after_empty_text.split("---", 2)[1]
    assert _body_after_mirror(after_empty_text) == before_empty_body
    assert (
        _meta.read("ch0004", project_context=_meta.legacy_context(root)).status
        == "archive"
    )


def test_e03_3_mv_and_set_assign_leave_absent_keys_absent(tmp_path: Path) -> None:
    """E-03 (3): `aw research mv` and `aw research set-assign` store fields in the log and keep the YAML mirror minimal."""
    root = _init_repo(tmp_path)
    src_mv = _seed_doc(
        root,
        "20260701-charset-03-ch0005-no-model.notes.md",
        id6="ch0005",
        order="03",
        model=None,
        status=None,
    )
    before_mv_body = _body_after_mirror(src_mv.read_text(encoding="utf-8"))

    rc, out, err = _run_cli(
        [
            "research",
            "mv",
            "ch0005",
            "--model",
            "sonnet5high",
            "--apply",
            "--dir",
            str(root),
        ]
    )
    assert rc == 0, f"mv --model failed: {out}\n{err}"

    dst_mv = _find_by_id6(root, "ch0005")
    assert dst_mv.name == "20260701-charset-03-ch0005-no-model.sonnet5high.notes.md"
    after_mv_text = dst_mv.read_text(encoding="utf-8")
    assert _body_after_mirror(after_mv_text) == before_mv_body
    assert "\nmodel:" not in after_mv_text.split("---", 2)[1]
    st_mv = _meta.read("ch0005", project_context=_meta.legacy_context(root))
    assert st_mv.fields.get("model") == "sonnet5high"

    src_sa = _seed_doc(
        root,
        "20260701-charset-04-ch0006-no-order-model.notes.md",
        id6="ch0006",
        order=None,
        model=None,
        status=None,
    )
    before_sa_body = _body_after_mirror(src_sa.read_text(encoding="utf-8"))

    rc2, out2, err2 = _run_cli(
        [
            "research",
            "set-assign",
            "ch0006",
            "--set",
            "assigned",
            "--order",
            "7",
            "--date",
            "20260815",
            "--apply",
            "--dir",
            str(root),
        ]
    )
    assert rc2 == 0, f"set-assign failed: {out2}\n{err2}"

    dst_sa = _find_by_id6(root, "ch0006")
    assert dst_sa.name == "20260815-assigned-07-ch0006-no-order-model.notes.md"
    after_sa_text = dst_sa.read_text(encoding="utf-8")
    assert _body_after_mirror(after_sa_text) == before_sa_body
    fm_block = after_sa_text.split("---", 2)[1]
    assert "order:" not in fm_block
    assert "model:" not in fm_block
    st_sa = _meta.read("ch0006", project_context=_meta.legacy_context(root))
    assert st_sa.fields.get("set") == "assigned"
    assert st_sa.fields.get("order") == 7


def test_e03_4_only_edited_frontmatter_lines_differ_and_no_workflow_history(
    tmp_path: Path,
) -> None:
    """E-03 (4): moved files preserve body lines, update log fields, and have no `## Workflow history`."""
    root = _init_repo(tmp_path)
    src_mv = _seed_doc(
        root,
        "20260701-charset-03-ch0007-diff-mv.notes.md",
        id6="ch0007",
        order="03",
        model="",
        kind="notes",
        status=None,
    )
    before_mv_body = _body_after_mirror(src_mv.read_text(encoding="utf-8"))

    rc, out, err = _run_cli(
        [
            "research",
            "mv",
            "ch0007",
            "--slug",
            "renamed-mv",
            "--model",
            "opus55high",
            "--kind",
            "findings",
            "--apply",
            "--dir",
            str(root),
        ]
    )
    assert rc == 0, f"mv failed: {out}\n{err}"

    dst_mv = _find_by_id6(root, "ch0007")
    assert dst_mv.name == "20260701-charset-03-ch0007-renamed-mv.opus55high.findings.md"
    after_mv_text = dst_mv.read_text(encoding="utf-8")
    assert _body_after_mirror(after_mv_text) == before_mv_body
    assert "## Workflow history" not in after_mv_text
    st_mv = _meta.read("ch0007", project_context=_meta.legacy_context(root))
    assert st_mv.fields.get("model") == "opus55high"
    assert st_mv.fields.get("research_kind") == "findings"

    src_sa = _seed_doc(
        root,
        "20260701-charset-04-ch0008-diff-sa.notes.md",
        id6="ch0008",
        order="04",
        model="",
        status=None,
    )
    before_sa_body = _body_after_mirror(src_sa.read_text(encoding="utf-8"))

    rc2, out2, err2 = _run_cli(
        [
            "research",
            "set-assign",
            "ch0008",
            "--set",
            "grpset",
            "--order",
            "2",
            "--date",
            "20260820",
            "--apply",
            "--dir",
            str(root),
        ]
    )
    assert rc2 == 0, f"set-assign failed: {out2}\n{err2}"

    dst_sa = _find_by_id6(root, "ch0008")
    assert dst_sa.name == "20260820-grpset-02-ch0008-diff-sa.notes.md"
    after_sa_text = dst_sa.read_text(encoding="utf-8")
    assert _body_after_mirror(after_sa_text) == before_sa_body
    assert "## Workflow history" not in after_sa_text
    st_sa = _meta.read("ch0008", project_context=_meta.legacy_context(root))
    assert st_sa.fields.get("set") == "grpset"
    assert st_sa.fields.get("order") == 2


def test_e03_5_order_keeps_two_digit_nn_form(tmp_path: Path) -> None:
    """E-03 (5): destination filename keeps two-digit `NN` form (3-digit when >= 100) and log order stays in sync."""
    root = _init_repo(tmp_path)
    _seed_doc(
        root,
        "20260701-charset-05-ch0009-order-mv.notes.md",
        id6="ch0009",
        order="05",
        status="todo",
    )
    rc, out, err = _run_cli(
        ["rename", "research", "ch0009", "--order", "1", "--apply", "--dir", str(root)]
    )
    assert rc == 0, f"rename research --order 1 failed: {out}\n{err}"

    dst1 = _find_by_id6(root, "ch0009")
    assert dst1.name == "20260701-charset-01-ch0009-order-mv.notes.md"
    st1 = _meta.read("ch0009", project_context=_meta.legacy_context(root))
    assert st1.fields.get("order") == 1
    entries1, drift1 = _ridx._scan_docs(
        root / ".aw" / "records" / "research", repo_root=root
    )
    assert drift1 == []
    assert {e.id6: e.order for e in entries1}["ch0009"] == "01"

    rc2, out2, err2 = _run_cli(
        [
            "rename",
            "research",
            "ch0009",
            "--order",
            "129",
            "--apply",
            "--dir",
            str(root),
        ]
    )
    assert rc2 == 0, f"rename research --order 129 failed: {out2}\n{err2}"

    dst2 = _find_by_id6(root, "ch0009")
    assert dst2.name == "20260701-charset-129-ch0009-order-mv.notes.md"
    st2 = _meta.read("ch0009", project_context=_meta.legacy_context(root))
    assert st2.fields.get("order") == 129
    entries2, drift2 = _ridx._scan_docs(
        root / ".aw" / "records" / "research", repo_root=root
    )
    assert drift2 == []
    assert {e.id6: e.order for e in entries2}["ch0009"] == "129"

    _seed_doc(
        root,
        "20260701-charset-06-ch0010-order-sa.notes.md",
        id6="ch0010",
        order="06",
        status="todo",
    )
    rc3, out3, err3 = _run_cli(
        [
            "research",
            "set-assign",
            "ch0010",
            "--set",
            "saset",
            "--order",
            "9",
            "--date",
            "20260825",
            "--apply",
            "--dir",
            str(root),
        ]
    )
    assert rc3 == 0, f"set-assign --start-order 9 failed: {out3}\n{err3}"

    dst3 = _find_by_id6(root, "ch0010")
    assert dst3.name == "20260825-saset-09-ch0010-order-sa.notes.md"
    st3 = _meta.read("ch0010", project_context=_meta.legacy_context(root))
    assert st3.fields.get("order") == 9
    entries3, drift3 = _ridx._scan_docs(
        root / ".aw" / "records" / "research", repo_root=root
    )
    assert drift3 == []
    assert {e.id6: e.order for e in entries3}["ch0010"] == "09"

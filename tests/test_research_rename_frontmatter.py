"""Tests for research rename frontmatter updates and consistency.

Covers IPD 95pav-voz56 (backlog 75kib-xuk96):
- Frontmatter set, order, kind, and model (conditional on name facet) updated in same transaction as rename.
- `aw find research` resolves a regrouped record to its new path.
- Preserves document body byte-for-byte even when body contains literal frontmatter keys.
- Preserves unrelated frontmatter keys and model provenance on facet-less names.
- Idempotent repeated regrouping.
- Works across both spellings of group (aw group research, aw research set-assign)
  and rename (aw rename research, aw research mv).
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import subprocess

import pytest

from agent_workflows import artifact_meta as _meta, cli, research_contract as R
from tests.record_builder import RecordBuilder, assert_field


@pytest.fixture
def temp_git_repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "config", "user.name", "Agent Tests"], cwd=tmp_path, check=True
    )
    subprocess.run(
        ["git", "config", "user.email", "tests@example.com"], cwd=tmp_path, check=True
    )
    return tmp_path


def _commit_research_shard_file(
    repo_dir: Path,
    filename: str,
    *,
    id6: str = "k7m2xq",
    when: str = "2026-09-01",
    set_id: str = "oldsetid",
    order: int = 3,
    topic: list[str] | None = None,
    model: str = "",
    research_kind: str = "notes",
    status: str = "reference",
    outcome: str = "none-yet",
    summary: str = "A demo doc",
    consumed_by: list[str] | None = None,
    body: str = "\n## Notes\nSome demo notes.\n",
) -> Path:
    rdir = repo_dir / ".aw" / "records" / "research" / "reference" / "202609"
    rdir.mkdir(parents=True, exist_ok=True)
    fields: dict[str, object] = {
        "created": when,
        "set": set_id,
        "order": order,
        "topic": topic if topic is not None else ["demo"],
        "research_kind": research_kind,
        "status": status,
        "outcome": outcome,
        "summary": summary,
    }
    if model:
        fields["model"] = model
    if consumed_by is not None:
        fields["consumed_by"] = consumed_by
    path = RecordBuilder(repo_dir).materialize(
        "research",
        id6=id6,
        fields=fields,
        body=body,
        destination=rdir / filename,
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(
        ["git", "commit", "-m", f"seed {filename}", "-q"], cwd=repo_dir, check=True
    )
    return path


def _meta_fields(repo_dir: Path, id6: str) -> dict:
    return dict(_meta.read(id6, project_context=_meta.legacy_context(repo_dir)).fields)


def _run_cli(args: list[str]) -> tuple[int, str, str]:
    buf_out = io.StringIO()
    buf_err = io.StringIO()
    with redirect_stdout(buf_out), redirect_stderr(buf_err):
        rc = cli.main(args)
    return rc, buf_out.getvalue(), buf_err.getvalue()


def _find_doc_by_id6(repo_dir: Path, id6: str) -> Path:
    rdir = repo_dir / ".aw" / "records" / "research"
    matches = list(rdir.glob(f"**/*{id6}*.md"))
    assert len(matches) == 1, f"Expected 1 file matching id6 {id6}, found {matches}"
    return matches[0]


def test_regroup_updates_set_and_order_frontmatter(temp_git_repo: Path):
    """E-01(a): aw group research updates set: and order: in metadata to match destination filename."""
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-k7m2xq-a-demo-doc.notes.md",
    )
    rc, out, err = _run_cli(
        [
            "group",
            "research",
            "k7m2xq",
            "--set",
            "newsetid",
            "--order",
            "1",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"group failed: {out}\n{err}"
    dst = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    assert_field(dst, "set", "newsetid")
    assert_field(dst, "order", 1)


def test_mv_model_updates_model_frontmatter(temp_git_repo: Path):
    """E-01(b): aw research mv --model updates model: in metadata."""
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-k7m2xq-a-demo-doc.notes.md",
    )
    rc, out, err = _run_cli(
        [
            "research",
            "mv",
            "k7m2xq",
            "--model",
            "sonnet5high",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"mv --model failed: {out}\n{err}"
    dst = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    assert_field(dst, "model", "sonnet5high")


def test_mv_kind_updates_kind_frontmatter(temp_git_repo: Path):
    """E-01(c): aw research mv --kind updates research_kind in metadata."""
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-k7m2xq-a-demo-doc.notes.md",
    )
    rc, out, err = _run_cli(
        [
            "research",
            "mv",
            "k7m2xq",
            "--kind",
            "findings",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"mv --kind failed: {out}\n{err}"
    dst = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    assert_field(dst, "research_kind", "findings")


def test_regroup_find_resolves_regrouped_path(temp_git_repo: Path):
    """E-02: After a regroup, `aw find research` shows the regrouped path, which exists on disk."""
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-k7m2xq-a-demo-doc.notes.md",
    )

    rc, out, err = _run_cli(
        [
            "group",
            "research",
            "k7m2xq",
            "--set",
            "newsetid",
            "--order",
            "1",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"group failed: {out}\n{err}"

    regrouped = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    assert "-newsetid-01-k7m2xq-" in regrouped.name
    rel_path = regrouped.relative_to(temp_git_repo).as_posix()

    rc_find, out_find, err_find = _run_cli(
        ["find", "research", "k7m2xq", "--dir", str(temp_git_repo)]
    )
    assert rc_find == 0, f"find failed: {out_find}\n{err_find}"
    assert rel_path in out_find, f"find did not show {rel_path}: {out_find}"
    assert "oldsetid" not in out_find


def test_alternate_spelling_research_set_assign(temp_git_repo: Path):
    """E-06(a): aw research set-assign updates set: and order: in metadata."""
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-k7m2xq-a-demo-doc.notes.md",
    )
    rc, out, err = _run_cli(
        [
            "research",
            "set-assign",
            "k7m2xq",
            "--set",
            "newsetid",
            "--order",
            "1",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"set-assign failed: {out}\n{err}"
    dst = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    assert_field(dst, "set", "newsetid")
    assert_field(dst, "order", 1)


def test_alternate_spelling_rename_research(temp_git_repo: Path):
    """E-06(b): aw rename research reconciles metadata order to match destination filename."""
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-01-k7m2xq-a-demo-doc.notes.md",
        order=3,
    )
    rc, out, err = _run_cli(
        [
            "rename",
            "research",
            "k7m2xq",
            "--slug",
            "renamed-slug",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"rename research failed: {out}\n{err}"
    dst = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    assert_field(dst, "order", 1)


def test_rename_research_with_set(temp_git_repo: Path):
    """aw rename research <id6> --set updates set in name and metadata, preserving date and order."""
    _commit_research_shard_file(
        temp_git_repo,
        "20261014-oldsetid-01-k7m2xq-a-demo-doc.notes.md",
        order=1,
    )
    rc, out, err = _run_cli(
        [
            "rename",
            "research",
            "k7m2xq",
            "--set",
            "testmonsel",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"rename research failed: {out}\n{err}"
    dst = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    assert dst.name == "20261014-testmonsel-01-k7m2xq-a-demo-doc.notes.md"
    assert_field(dst, "set", "testmonsel")
    assert_field(dst, "order", 1)


def test_rename_research_with_set_and_slug(temp_git_repo: Path):
    """aw rename research <id6> --set and --slug updates both while preserving date and order."""
    _commit_research_shard_file(
        temp_git_repo,
        "20261014-oldsetid-01-k7m2xq-a-demo-doc.notes.md",
        order=1,
    )
    rc, out, err = _run_cli(
        [
            "rename",
            "research",
            "k7m2xq",
            "--set",
            "testmonsel",
            "--slug",
            "new-demo-slug",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"rename research failed: {out}\n{err}"
    dst = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    assert dst.name == "20261014-testmonsel-01-k7m2xq-new-demo-slug.notes.md"
    assert_field(dst, "set", "testmonsel")


def test_rename_research_refuses_too_long_setid(temp_git_repo: Path):
    """aw rename research <id6> --set refuses setid > 24 characters."""
    _commit_research_shard_file(
        temp_git_repo,
        "20261014-oldsetid-01-k7m2xq-a-demo-doc.notes.md",
        order=1,
    )
    rc, out, err = _run_cli(
        [
            "rename",
            "research",
            "k7m2xq",
            "--set",
            "this-set-id-is-way-too-long-to-be-allowed",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 2


def test_body_preservation_with_literal_frontmatter_keys(temp_git_repo: Path):
    """E-05(a): Body containing literal set:, order:, model:, kind: lines is byte-preserved."""
    body_text = (
        "\n## Analysis Body\n"
        "Literal frontmatter keys in body that must not be changed:\n"
        "set: oldsetid\n"
        "order: 03\n"
        "model: sonnet5high\n"
        "kind: notes\n"
        "End of body.\n"
    )
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-k7m2xq-a-demo-doc.notes.md",
        body=body_text,
    )
    rc, out, err = _run_cli(
        [
            "group",
            "research",
            "k7m2xq",
            "--set",
            "newsetid",
            "--order",
            "1",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"group failed: {out}\n{err}"
    dst = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    text = dst.read_text(encoding="utf-8")
    assert text.endswith(body_text), "Body region must be byte-for-byte preserved"
    assert_field(dst, "set", "newsetid")
    assert_field(dst, "order", 1)


def test_regroup_frontmatter_write_idempotence(temp_git_repo: Path):
    """E-05(b): Regrouping an already-consistent document is idempotent and leaves file byte-identical."""
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-k7m2xq-a-demo-doc.notes.md",
    )
    rc1, out1, err1 = _run_cli(
        [
            "group",
            "research",
            "k7m2xq",
            "--set",
            "newsetid",
            "--order",
            "1",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc1 == 0, f"first group failed: {out1}\n{err1}"
    dst1 = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    content1 = dst1.read_bytes()

    rc2, out2, err2 = _run_cli(
        [
            "group",
            "research",
            "k7m2xq",
            "--set",
            "newsetid",
            "--order",
            "1",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc2 == 0, f"second group failed: {out2}\n{err2}"
    dst2 = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    content2 = dst2.read_bytes()

    assert (
        content1 == content2
    ), "Repeated identical regroup must leave content byte-identical"


def test_unrelated_frontmatter_keys_are_unmutated(temp_git_repo: Path):
    """E-05(c): Unrelated metadata keys (id, created, topic, status, outcome, summary, consumed_by) are untouched."""
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-k7m2xq-a-demo-doc.notes.md",
        topic=["testing", "guards"],
        status="todo",
        summary="Detailed custom summary for regression test",
        consumed_by=["plan-ref-123456"],
    )
    rc, out, err = _run_cli(
        [
            "group",
            "research",
            "k7m2xq",
            "--set",
            "newsetid",
            "--order",
            "1",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"group failed: {out}\n{err}"
    dst = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    assert_field(dst, "id", "k7m2xq")
    fm = _meta_fields(temp_git_repo, "k7m2xq")
    assert fm["created"] == "2026-09-01"
    assert fm["topic"] == ["testing", "guards"]
    assert fm["status"] == "todo"
    assert fm["outcome"] == "none-yet"
    assert fm["summary"] == "Detailed custom summary for regression test"
    assert fm["consumed_by"] == ["plan-ref-123456"]


def test_gate_agreement_on_all_four_fields(temp_git_repo: Path):
    """E-05(d): aw research index --check passes and `aw show` reports set, order, model, kind matching new name."""
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-k7m2xq-a-demo-doc.sonnet5high.notes.md",
        model="sonnet5high",
    )
    rc, out, err = _run_cli(
        [
            "group",
            "research",
            "k7m2xq",
            "--set",
            "newsetid",
            "--order",
            "1",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"group failed: {out}\n{err}"

    # Validate gate passes
    rc_chk, out_chk, err_chk = _run_cli(
        ["index", "research", "--check", "--dir", str(temp_git_repo)]
    )
    assert rc_chk == 0, f"index --check failed: {out_chk}\n{err_chk}"

    # Validate the replayed metadata state (spec 45xew-rij49 4.5: the cache replaces INDEX.json)
    rc_show, out_show, err_show = _run_cli(
        ["show", "k7m2xq", "--format", "json", "--dir", str(temp_git_repo)]
    )
    assert rc_show == 0, f"show failed: {out_show}\n{err_show}"
    entries = [
        e for e in json.loads(out_show)["data"]["records"] if e.get("id6") == "k7m2xq"
    ]
    assert len(entries) == 1
    entry = entries[0]
    assert "-newsetid-01-k7m2xq-" in entry["path"]
    assert entry["set"] == "newsetid"
    assert entry["order"] == 1
    assert entry["fields"]["model"] == "sonnet5high"
    assert entry["fields"]["research_kind"] == "notes"
    assert not (temp_git_repo / ".aw" / "records" / "research" / "INDEX.json").exists()


def test_model_provenance_preserved_on_facetless_name(temp_git_repo: Path):
    """E-05(e): A record with no model facet in filename retains populated model in metadata on regroup."""
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-k7m2xq-a-demo-doc.notes.md",
        model="sonnet5high",
    )
    rc, out, err = _run_cli(
        [
            "group",
            "research",
            "k7m2xq",
            "--set",
            "newsetid",
            "--order",
            "1",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"group failed: {out}\n{err}"
    dst = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    assert_field(dst, "model", "sonnet5high")


def test_model_and_kind_preserved_through_mv_slug(temp_git_repo: Path):
    """E-05(f): aw research mv --slug preserves existing model and kind in metadata."""
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-k7m2xq-a-demo-doc.sonnet5high.notes.md",
        model="sonnet5high",
    )
    rc, out, err = _run_cli(
        [
            "research",
            "mv",
            "k7m2xq",
            "--slug",
            "updated-slug",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"mv --slug failed: {out}\n{err}"
    dst = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    assert_field(dst, "model", "sonnet5high")
    assert_field(dst, "research_kind", "notes")


def test_tier_independence_sibling_interaction(temp_git_repo: Path):
    """E-05(g): Disagreement between initial filename NN and metadata order resolves to destination name."""
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-01-k7m2xq-a-demo-doc.notes.md",
        order=3,
    )
    rc, out, err = _run_cli(
        [
            "group",
            "research",
            "k7m2xq",
            "--set",
            "newsetid",
            "--order",
            "2",
            "--apply",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc == 0, f"group failed: {out}\n{err}"
    dst = _find_doc_by_id6(temp_git_repo, "k7m2xq")
    parsed, _ = R.parse_name(dst.name)
    assert parsed is not None
    assert parsed.order == "02"
    assert_field(dst, "order", 2)


def test_preview_announces_frontmatter_metadata_write(temp_git_repo: Path):
    """E-04: Dry run announces metadata write with exactly the fields that apply will write."""
    # Case A: with model facet in destination name
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-k7m2xq-a-demo-doc.sonnet5high.notes.md",
        model="sonnet5high",
    )
    rc1, out1, err1 = _run_cli(
        [
            "group",
            "research",
            "k7m2xq",
            "--set",
            "newsetid",
            "--order",
            "1",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc1 == 0, f"preview failed: {out1}\n{err1}"
    assert "--- would set metadata set/order/model/kind in " in out1

    # Case B: without model facet in destination name
    _commit_research_shard_file(
        temp_git_repo,
        "20260901-oldsetid-03-ab12cd-a-demo-doc.notes.md",
        id6="ab12cd",
    )
    rc2, out2, err2 = _run_cli(
        [
            "group",
            "research",
            "ab12cd",
            "--set",
            "newsetid",
            "--order",
            "2",
            "--dir",
            str(temp_git_repo),
        ]
    )
    assert rc2 == 0, f"preview failed: {out2}\n{err2}"
    assert "--- would set metadata set/order/kind in " in out2

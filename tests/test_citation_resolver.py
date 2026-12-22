"""Behavioral tests for durable citation resolver, `aw check citations`, `aw ipd begin`, and `build_prompt`.

Covers spec 34var-nim29 Section 11.1, Section 11.2, AC-13, MD-5, MD-10, MD-18
(Set revsteps2 IPD 79rov-coh11 E-01, E-02, E-04, V-01, V-02, V-04).
"""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Tuple

import pytest

from agent_workflows import (
    check_engine,
    citation_resolver,
    cli,
    ipd_lifecycle,
    runner_shared,
)
from tests.record_builder import RecordBuilder


def _init_git_repo(repo: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    return repo


def _run_cli(argv: list[str]) -> Tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


@pytest.mark.core
def test_python_symbols_ast_resolution(tmp_path: Path) -> None:
    """V-01 / AC-13: Python AST symbol resolution, renamed symbol -> not-found, trailing line hint."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "mod.py").write_text(
        "MAX_ITEMS = 42\n"
        "\n"
        "def top_func():\n"
        "    def inner_func():\n"
        "        return 1\n"
        "    return inner_func()\n"
        "\n"
        "class Widget:\n"
        "    VALUE: int = 7\n"
        "    def render(self):\n"
        "        return self.VALUE\n",
        encoding="utf-8",
    )
    (src_dir / "gen.py").write_text(
        "def generate_index():\n    return 'ok'\n",
        encoding="utf-8",
    )
    doc = tmp_path / "plan.md"
    doc.write_text(
        "See `src/mod.py::top_func` and `src/mod.py::Widget.render`.\n"
        "Also `src/mod.py::top_func.inner_func` and `src/mod.py::MAX_ITEMS`.\n"
        "Line hint: `src/mod.py::top_func:999` and `src/mod.py::Widget.VALUE` (line 555).\n"
        "Generated via `src/gen.py::generate_index`.\n"
        "Renamed: `src/mod.py::renamed_func` and `src/mod.py::Widget.old_render`.\n",
        encoding="utf-8",
    )

    results = citation_resolver.resolve_file(tmp_path, doc)
    by_anchor = {r.entry.anchor: r for r in results}

    assert by_anchor["top_func"].status == "ok"
    assert by_anchor["top_func"].match_kind == "symbol"
    assert by_anchor["Widget.render"].status == "ok"
    assert by_anchor["top_func.inner_func"].status == "ok"
    assert by_anchor["MAX_ITEMS"].status == "ok"
    assert by_anchor["generate_index"].status == "ok"
    assert by_anchor["Widget.VALUE"].status == "ok"
    assert by_anchor["Widget.VALUE"].entry.line_hint == 555

    # Trailing line number `:999` is treated as a hint, not a failure.
    hinted = [
        r for r in results if r.entry.anchor == "top_func" and r.entry.line_hint == 999
    ]
    assert len(hinted) == 1
    assert hinted[0].status == "ok"

    assert by_anchor["renamed_func"].status == "not-found"
    assert by_anchor["renamed_func"].match_kind == "symbol"
    assert by_anchor["Widget.old_render"].status == "not-found"


@pytest.mark.core
def test_non_python_symbol_search_match(tmp_path: Path) -> None:
    """V-01: Non-Python symbol paths fall back to text search and report match_kind='search-match'."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "app.ts").write_text(
        "export function parseConfig(raw: string) { return raw; }\n",
        encoding="utf-8",
    )
    doc = tmp_path / "plan.md"
    doc.write_text(
        "Found: `src/app.ts::parseConfig`.\n" "Missing: `src/app.ts::removedHelper`.\n",
        encoding="utf-8",
    )

    results = citation_resolver.resolve_file(tmp_path, doc)
    by_anchor = {r.entry.anchor: r for r in results}
    assert by_anchor["parseConfig"].status == "ok"
    assert by_anchor["parseConfig"].match_kind == "search-match"
    assert by_anchor["removedHelper"].status == "not-found"
    assert by_anchor["removedHelper"].match_kind == "search-match"


@pytest.mark.core
def test_markdown_heading_exact_and_ambiguous(tmp_path: Path) -> None:
    """V-01: Markdown headings match exact ATX text outside fenced code blocks."""
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "guide.md").write_text(
        "# Title\n"
        "\n"
        "## Unique Section\n"
        "\n"
        "```markdown\n"
        "## Fenced Only Heading\n"
        "```\n"
        "\n"
        "## Repeated Heading\n"
        "\n"
        "## Repeated Heading\n",
        encoding="utf-8",
    )
    plan = tmp_path / "plan.md"
    plan.write_text(
        "- `docs/guide.md#Unique Section`\n"
        "- `docs/guide.md#Repeated Heading`\n"
        "- `docs/guide.md#Fenced Only Heading`\n"
        "- `docs/guide.md#No Such Heading`\n",
        encoding="utf-8",
    )

    results = citation_resolver.resolve_file(tmp_path, plan)
    by_anchor = {r.entry.anchor: r for r in results}
    assert by_anchor["Unique Section"].status == "ok"
    assert by_anchor["Unique Section"].match_kind == "heading"
    assert by_anchor["Repeated Heading"].status == "ambiguous"
    assert by_anchor["Fenced Only Heading"].status == "not-found"
    assert by_anchor["No Such Heading"].status == "not-found"


@pytest.mark.core
def test_markdown_link_with_hyphenated_filename_not_matched_as_bare_heading(
    tmp_path: Path,
) -> None:
    """Markdown links like `[label](cli-output-contract.md#slug)` must not match `output-contract.md#slug`."""
    docs = tmp_path / "docs"
    docs.mkdir()
    guide = docs / "guide.md"
    guide.write_text(
        "See [Contract](cli-output-contract.md#11-color-precedence) for details.\n",
        encoding="utf-8",
    )
    results = citation_resolver.resolve_file(tmp_path, guide)
    assert results == []


@pytest.mark.core
def test_quoted_text_unique_ambiguous_and_md18_escapes(tmp_path: Path) -> None:
    """V-01 / AC-13 / MD-18: `path` \"text\" with \\\" and \\\\ unescaping, unique vs ambiguous, line hint."""
    src = tmp_path / "src"
    src.mkdir()
    (src / "sample.py").write_text(
        'MSG = "other line"\n'
        "ESCAPED_LINE = 'say \"hi\" \\ end'\n"
        "DUP = 'repeated sentinel'\n"
        "DUP2 = 'repeated sentinel'\n"
        "UNIQUE = 'only once here'\n"
        "RAW_BS = r'a\\nb'\n",
        encoding="utf-8",
    )
    plan = tmp_path / "plan.md"
    plan.write_text(
        'Unique with hint: `src/sample.py` "only once here" (line 999).\n'
        'Escaped quote and backslash: `src/sample.py` "say \\"hi\\" \\\\ end".\n'
        'Literal unknown escape: `src/sample.py` "a\\nb".\n'
        'Ambiguous: `src/sample.py` "repeated sentinel".\n'
        'Missing: `src/sample.py` "does not exist".\n',
        encoding="utf-8",
    )

    results = citation_resolver.resolve_file(tmp_path, plan)
    by_anchor = {r.entry.anchor: r for r in results}

    assert by_anchor["only once here"].status == "ok"
    assert by_anchor["only once here"].match_kind == "quoted-text"
    assert by_anchor["only once here"].entry.line_hint == 999

    # Single-pass unescaping: \" -> " and \\ -> \, matching ESCAPED_LINE (unique occurrence).
    escaped_key = 'say "hi" \\ end'
    assert escaped_key in by_anchor
    assert by_anchor[escaped_key].status == "ok"

    # Unknown escape \n stays literal two characters `\n`.
    assert r"a\nb" in by_anchor
    assert by_anchor[r"a\nb"].status == "ok"

    assert by_anchor["repeated sentinel"].status == "ambiguous"
    assert by_anchor["does not exist"].status == "not-found"


@pytest.mark.core
def test_record_identifiers_meta_leaves_and_decisions(tmp_path: Path) -> None:
    """V-01: Record IDs via artifact_meta, same-plan E/V leaves, and D<N> against DECISIONS.md."""
    RecordBuilder(tmp_path).spec(
        title="Sample Spec",
        when="2026-10-17",
        id6="34var-nim29",
        set="revsteps",
        order=1,
        slug="sample-spec",
        status="implementing",
        body="## Requirements\n\n- R-3: Durable citations.\n",
    )
    (tmp_path / "DECISIONS.md").write_text(
        "# Decisions\n\n### D153. Durable anchor rule\n\nDetails.\n",
        encoding="utf-8",
    )
    plan = tmp_path / "20261208-demo-01-12bab-cac34-test.ipd.md"
    plan.write_text(
        "---\n"
        "id: 12bab-cac34\n"
        "status: approved\n"
        "---\n"
        "# IPD: Test\n\n"
        "## Goal\n\n"
        "Per `34var-nim29 R-3` and `34var-nim29` and D153.\n"
        "Missing item: `34var-nim29 R-99`. Missing spec: `99bup-zif99`. Missing decision: D999.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 First step\n"
        "  - Depends on: none\n"
        "- [ ] E-02 Second step\n"
        "  - Depends on: E-01, E-99\n\n"
        "## Validation and cross-check\n\n"
        "- [ ] V-01 validates E-01\n",
        encoding="utf-8",
    )

    results = citation_resolver.resolve_file(tmp_path, plan)
    by_anchor = {r.entry.anchor: r for r in results}

    assert by_anchor["34var-nim29 R-3"].status == "ok"
    assert by_anchor["34var-nim29"].status == "ok"
    assert by_anchor["D153"].status == "ok"
    assert by_anchor["E-01"].status == "ok"

    assert by_anchor["34var-nim29 R-99"].status == "not-found"
    assert by_anchor["99bup-zif99"].status == "not-found"
    assert by_anchor["D999"].status == "not-found"
    assert by_anchor["E-99"].status == "not-found"


@pytest.mark.core
def test_proposed_target_exemption_oq01(tmp_path: Path) -> None:
    """V-01 / OQ-01: Trailing `(proposed)` (case-insensitive, punctuation-tolerant) is exempted."""
    plan = tmp_path / "plan.md"
    plan.write_text(
        "Create `src/new.py::parse` (proposed).\n"
        "Also `src/new.py::format` (Proposed), and `docs/new.md#Overview` (PROPOSED);\n"
        'And `src/new.py` "def parse" (proposed)!\n'
        "Unmarked missing: `src/unmarked.py::parse`.\n",
        encoding="utf-8",
    )

    results = citation_resolver.resolve_file(tmp_path, plan)

    for key in ("parse", "format", "Overview", "def parse"):
        matched = [r for r in results if r.entry.anchor == key and r.entry.proposed]
        assert len(matched) == 1
        assert matched[0].status == "ok"
        assert matched[0].match_kind == "proposed"

    unmarked = [r for r in results if r.entry.target_path == "src/unmarked.py"]
    assert len(unmarked) == 1
    assert unmarked[0].status == "file-missing"


def test_moved_file_detected_via_git_rename(tmp_path: Path) -> None:
    """V-01: Moved file reports status='moved-to' with resolved_path='<new-path>'."""
    repo = _init_git_repo(tmp_path)
    src = repo / "src"
    src.mkdir()
    (src / "old_mod.py").write_text("def helper():\n    return 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "src/old_mod.py"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "add old_mod"], cwd=repo, check=True)
    subprocess.run(
        ["git", "mv", "src/old_mod.py", "src/new_mod.py"], cwd=repo, check=True
    )
    subprocess.run(
        ["git", "commit", "-q", "-m", "rename to new_mod"], cwd=repo, check=True
    )

    plan = repo / "plan.md"
    plan.write_text("Calls `src/old_mod.py::helper`.\n", encoding="utf-8")

    results = citation_resolver.resolve_file(repo, plan)
    assert len(results) == 1
    assert results[0].status == "moved-to"
    assert results[0].resolved_path == "src/new_mod.py"
    assert results[0].status_label == "moved-to src/new_mod.py"


@pytest.mark.core
def test_path_containment_binary_syntax_error_and_ignored_blocks(
    tmp_path: Path,
) -> None:
    """V-01: Reject .. / absolute paths as file-missing; guard binary & SyntaxError; ignore fences/tracebacks/diagnostics."""
    outside = tmp_path / "outside.py"
    outside.write_text("def secret():\n    return 1\n", encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "broken.py").write_text("def bad(:\n    pass\n", encoding="utf-8")
    (repo / "blob.bin").write_bytes(b"\x00\x01\x02hello\x00world")

    plan = repo / "plan.md"
    plan.write_text(
        f"Traversal: `../outside.py::secret` and `{outside.as_posix()}::secret`.\n"
        "Syntax error: `broken.py::bad`.\n"
        "Binary file: `blob.bin::hello`.\n"
        "\n"
        "```python\n"
        "# `ignored/in_fence.py::missing_sym`\n"
        "```\n"
        "\n"
        "~~~text\n"
        "`ignored/in_tilde.py::missing_sym`\n"
        "~~~\n"
        "\n"
        "  - Observed evidence:\n"
        "    ```text\n"
        "    `ignored/in_indented_fence.py::missing_sym`\n"
        '    `ignored/in_indented_fence.py` "dup"\n'
        "    ```\n"
        "\n"
        "```inline``` does not open a fence before `broken.py::bad`.\n"
        "\n"
        "Traceback (most recent call last):\n"
        '  File "src/ghost.py", line 42, in func\n'
        "src/ghost.py:42:1 IPD-E201 duplicate execution id E-04\n"
        "src/ghost.py:42: error: `src/ghost.py::not_a_citation`\n",
        encoding="utf-8",
    )

    results = citation_resolver.resolve_file(repo, plan)
    targets = [(r.entry.target_path, r.status) for r in results]

    assert ("../outside.py", "file-missing") in targets
    assert (outside.as_posix(), "file-missing") in targets
    assert targets.count(("broken.py", "not-found")) == 2
    assert ("blob.bin", "not-found") in targets
    # Nothing extracted from fenced blocks, tracebacks, or diagnostic lines.
    assert not any(
        (r.entry.target_path or "").startswith(("ignored/", "src/ghost.py"))
        for r in results
    )


@pytest.mark.core
def test_check_citations_cli_modes_and_nonblocking_exit(tmp_path: Path) -> None:
    """V-02 / AC-13: aw check citations human/--json/--agent exit 0 with info check.citation-unresolved."""
    assert check_engine.rule_spec("check.citation-unresolved").severity == "info"

    (tmp_path / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "mod.py").write_text(
        "def current_fn():\n    return 'dup'\nX = 'dup'\n",
        encoding="utf-8",
    )
    fixture = tmp_path / ".aw" / "records" / "plans" / "pending" / "fixture.md"
    fixture.write_text(
        "Renamed: `src/mod.py::renamed_fn`.\n"
        'Duplicated: `src/mod.py` "dup".\n'
        "Valid: `src/mod.py::current_fn`.\n",
        encoding="utf-8",
    )

    # Human mode: exit 0 even with unresolved citations
    rc_h, out_h, _err_h = _run_cli(
        ["check", "citations", str(fixture), "--dir", str(tmp_path)]
    )
    assert rc_h == 0
    assert "not-found" in out_h
    assert "ambiguous" in out_h

    # --json mode: exit 0, info diagnostics
    rc_j, out_j, _err_j = _run_cli(
        ["check", "citations", str(fixture), "--dir", str(tmp_path), "--json"]
    )
    assert rc_j == 0
    payload_j = json.loads(out_j)
    assert payload_j["exit_code"] == 0
    assert payload_j["status"] == "conforms"
    diags_j = payload_j["diagnostics"]
    assert len(diags_j) == 2
    assert all(d["rule"] == "check.citation-unresolved" for d in diags_j)
    assert all(d["severity"] == "info" for d in diags_j)

    # --agent mode: exit 0, aw.agent/v1 JSONL record with info counts
    rc_a, out_a, _err_a = _run_cli(
        ["check", "citations", str(fixture), "--dir", str(tmp_path), "--agent"]
    )
    assert rc_a == 0
    payload_a = json.loads(out_a.strip().splitlines()[-1])
    assert payload_a["schema"] == "aw.agent/v1"
    assert payload_a["exit"] == 0
    assert payload_a["outcome"] == "conforms"
    assert payload_a["findings"] == 2
    assert payload_a["findings_by_severity"] == {"error": 0, "warning": 0, "info": 2}
    assert all(
        d["rule"] == "check.citation-unresolved" for d in payload_a["diagnostics"]
    )

    # Default scan (no explicit path) scans pending plans and exits 0
    rc_def, out_def, _err_def = _run_cli(["check", "citations", "--dir", str(tmp_path)])
    assert rc_def == 0
    assert "2 unresolved citation(s)" in out_def

    # Explicit missing path returns exit 2 (cannot-run)
    rc_miss, _out_miss, _err_miss = _run_cli(
        ["check", "citations", "does-not-exist.md", "--dir", str(tmp_path)]
    )
    assert rc_miss == 2


def test_ipd_begin_emits_advisory_citations_and_exits_zero(tmp_path: Path) -> None:
    """V-04: aw ipd begin exits 0 and emits info check.citation-unresolved advisories on drifted citations."""
    # Backwards compatibility for 4- and 5-argument BeginResult callers
    br4 = ipd_lifecycle.BeginResult(0, None, None, "ok")
    assert br4.citation_advisories == ()
    br5 = ipd_lifecycle.BeginResult(0, None, None, "ok", ("f1",))
    assert br5.citation_advisories == ()

    repo = _init_git_repo(tmp_path)
    (repo / "src").mkdir()
    (repo / "src" / "mod.py").write_text(
        "def actual_fn():\n    return 1\n", encoding="utf-8"
    )

    plan_path = Path(
        RecordBuilder(repo).plan(
            title="Begin Advisory Plan",
            when="2026-12-08",
            id6="12cit-beg34",
            set="citbeg",
            order=1,
            slug="begin-advisory",
            status="approved",
            plan_role="child",
            scope_paths="src/mod.py",
            item_dependencies="none",
            priority="medium",
            work_kind="feature",
            author="test",
            highest_e_allocated="01",
            readiness="go",
            approval="2026-12-08, human (approved): test approval",
            body=(
                "## Goal\n\n"
                "Update `src/mod.py::drifted_fn` and keep `src/mod.py::actual_fn`.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "- [ ] E-01 Update `src/mod.py::drifted_fn`\n"
                "  - Depends on: none\n"
                "  - Expected outcome: updated\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n\n"
                "- None.\n\n"
                "## Findings\n\n"
                "- None.\n\n"
                "## Proposed changes (ordered, validatable)\n\n"
                "- Update `src/mod.py::actual_fn`.\n\n"
                "## Deferred / out of scope (with reason)\n\n"
                "- None.\n\n"
                "## Scope check\n\n"
                "- None.\n\n"
                "## Required tests / validation\n\n"
                "- Run pytest on `src/mod.py`.\n\n"
                "## Spec / documentation sync\n\n"
                "- None.\n\n"
                "## Open questions\n\n"
                "- None.\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: paste pytest output for `src/mod.py`\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required\n"
            ),
        )
    )
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=repo, check=True)

    # Direct API call
    res = ipd_lifecycle.begin(
        repo, plan_path, "test/model", timestamp="2026-12-21T00:00:00Z"
    )
    assert res.exit_code == 0
    assert res.receipt is not None
    assert len(res.citation_advisories) >= 1
    assert any("drifted_fn" in adv for adv in res.citation_advisories)

    # CLI JSON call
    rc, out, _err = _run_cli(
        [
            "ipd",
            "begin",
            "12cit-beg34",
            "--actor",
            "test/model",
            "--dir",
            str(repo),
            "--json",
        ]
    )
    assert rc == 0
    payload = json.loads(out)
    assert payload["exit_code"] == 0
    assert payload["status"] == "clean"
    assert len(payload["diagnostics"]) >= 1
    assert all(d["rule"] == "check.citation-unresolved" for d in payload["diagnostics"])
    assert all(d["severity"] == "info" for d in payload["diagnostics"])
    assert any("drifted_fn" in d["detail"] for d in payload["diagnostics"])
    assert len(payload["data"]["citation_advisories"]) >= 1


@pytest.mark.core
def test_build_prompt_appends_lane_safe_citation_report(tmp_path: Path) -> None:
    """V-04: build_prompt appends advisory citation block with strictly lane/repo-relative paths."""
    main_repo = tmp_path / "main-checkout"
    lane_root = tmp_path / "isolated-lane"
    run_dir = main_repo / ".aw" / "state" / "runs" / "run-1"
    run_dir.mkdir(parents=True)

    for root in (main_repo, lane_root):
        (root / "src").mkdir(parents=True, exist_ok=True)
        (root / "src" / "mod.py").write_text(
            "def ok_fn():\n    return 1\n", encoding="utf-8"
        )
        (root / ".aw" / "records" / "plans" / "pending").mkdir(
            parents=True, exist_ok=True
        )

    rel_plan = ".aw/records/plans/pending/20261208-demo-01-12prm-cit34-test.ipd.md"
    drifted_plan_text = (
        "---\nid: 12prm-cit34\nstatus: approved\n---\n"
        "# IPD: Demo\n\n## Goal\n\nCalls `src/mod.py::missing_sym`.\n"
    )
    (main_repo / rel_plan).write_text(drifted_plan_text, encoding="utf-8")
    (lane_root / rel_plan).write_text(drifted_plan_text, encoding="utf-8")

    state = {
        "run_id": "run-1",
        "repo": str(main_repo),
        "options": {"self_finalize": True},
    }
    item = {
        "position": 1,
        "id6": "12prm-cit34",
        "setid": "demo",
        "configured_file": rel_plan,
        "attempts": [],
    }
    labels = runner_shared.host_labels_for_driver_id("agy")
    assert labels is not None

    prompt = runner_shared.build_prompt(
        item,
        state,
        run_dir,
        lane_root / rel_plan,
        recovery=False,
        lane_root=lane_root,
        labels=labels,
    )
    assert "## Citation Check Report (advisory)" in prompt
    assert "src/mod.py::missing_sym" in prompt
    assert "not-found" in prompt
    # Lane containment: no absolute out-of-lane path anywhere in prompt
    assert str(main_repo) not in prompt
    cit_section = prompt.split("## Citation Check Report (advisory)", 1)[1].split(
        "\n## ", 1
    )[0]
    assert str(lane_root) not in cit_section
    assert rel_plan in cit_section

    # Clean plan omits the advisory citation block
    clean_text = (
        "---\nid: 12prm-cit34\nstatus: approved\n---\n"
        "# IPD: Demo\n\n## Goal\n\nCalls `src/mod.py::ok_fn`.\n"
    )
    (lane_root / rel_plan).write_text(clean_text, encoding="utf-8")
    clean_prompt = runner_shared.build_prompt(
        item,
        state,
        run_dir,
        lane_root / rel_plan,
        recovery=False,
        lane_root=lane_root,
        labels=labels,
    )
    assert "## Citation Check Report (advisory)" not in clean_prompt

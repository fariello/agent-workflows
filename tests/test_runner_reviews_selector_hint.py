"""Tests for refusing combined status selectors with actionable host hints (90rar-toj28).

Verifies that combining a status selector (`reviews`, `review`, `to-review`, or `all`)
with another selector in `oc_runipd.expand_selectors` / `agy_runipd.expand_selectors`
and in both hosts' `main()` CLI entry points raises `DriverError` (exit 2, no run
directory created) with the host-specific review or run command, while single status
selectors, ordinary multi-selector lists, and an exact Set literally named `reviews`
keep their existing behavior.
"""

from __future__ import annotations

import copy
import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import runner_shared
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests.record_builder import RecordBuilder
from tests.repo_template import copy_template_repo

pytestmark = pytest.mark.core

HOSTS = [
    pytest.param(oc_runipd, "aw oc run", "aw oc review", id="oc"),
    pytest.param(agy_runipd, "aw agy run", "aw agy review", id="agy"),
]


def _base_manifest(*, include_reviews_set: bool = False) -> dict[str, Any]:
    """Return a fresh in-memory manifest matching `build_dynamic_manifest` shape."""
    plans: dict[str, Any] = {
        "aaa111": {
            "set": "perfopt",
            "file": ".aw/records/plans/pending/20261121-perfopt-01-aaa111-speed-up.ipd.md",
            "status": "to-review",
            "order": 1,
            "dependencies": [],
            "kind": "child",
            "from_backlog": None,
        },
        "bbb222": {
            "set": "docs",
            "file": ".aw/records/plans/pending/20261121-docs-01-bbb222-to-review-cleanup.ipd.md",
            "status": "to-review",
            "order": 1,
            "dependencies": [],
            "kind": "child",
            "from_backlog": None,
        },
    }
    sets: dict[str, Any] = {
        "perfopt": {"order": ["aaa111"]},
        "docs": {"order": ["bbb222"]},
    }
    if include_reviews_set:
        plans["ccc333"] = {
            "set": "reviews",
            "file": ".aw/records/plans/pending/20261121-reviews-01-ccc333-audit.ipd.md",
            "status": "to-review",
            "order": 1,
            "dependencies": [],
            "kind": "child",
            "from_backlog": None,
        }
        sets["reviews"] = {"order": ["ccc333"]}
    return copy.deepcopy(
        {
            "schema_version": runner_shared.SCHEMA_VERSION,
            "plans": plans,
            "sets": sets,
        }
    )


@pytest.mark.parametrize(("host_mod", "cmd", "review_cmd"), HOSTS)
@pytest.mark.parametrize("status_tok", ["reviews", "review", "REVIEWS"])
def test_case_a_review_tokens_combined_with_set_refuse(
    host_mod: Any, cmd: str, review_cmd: str, status_tok: str
) -> None:
    manifest = _base_manifest()
    with pytest.raises(runner_shared.DriverError) as exc_info:
        host_mod.expand_selectors(manifest, [status_tok, "perfopt"])
    assert not isinstance(exc_info.value, runner_shared.EmptyStatusSelection)
    msg = str(exc_info.value)
    assert f"'{status_tok}' is a status selector and must be the only selector" in msg
    assert "it was combined with: perfopt." in msg
    if host_mod is oc_runipd:
        assert "aw oc review perfopt" in msg
        assert "aw oc run perfopt --action review" in msg
    else:
        assert "aw agy review perfopt" in msg
        assert "aw agy run perfopt --action review" in msg
    assert f"{review_cmd} perfopt (the same as {cmd} perfopt --action review)" in msg
    assert f"To review everything awaiting review, run: {review_cmd}." in msg
    assert "No run was started." in msg


@pytest.mark.parametrize(("host_mod", "cmd", "review_cmd"), HOSTS)
def test_case_b_to_review_combined_with_set_refuses_instead_of_filename_match(
    host_mod: Any, cmd: str, review_cmd: str
) -> None:
    manifest = _base_manifest()
    with pytest.raises(runner_shared.DriverError) as exc_info:
        host_mod.expand_selectors(manifest, ["to-review", "perfopt"])
    assert not isinstance(exc_info.value, runner_shared.EmptyStatusSelection)
    msg = str(exc_info.value)
    assert "'to-review' is a status selector and must be the only selector" in msg
    assert f"{review_cmd} perfopt" in msg
    assert f"{cmd} perfopt --action review" in msg
    assert "No run was started." in msg


@pytest.mark.parametrize(("host_mod", "cmd", "review_cmd"), HOSTS)
def test_case_c_all_combined_with_set_refuses(
    host_mod: Any, cmd: str, review_cmd: str
) -> None:
    del review_cmd
    manifest = _base_manifest()
    with pytest.raises(runner_shared.DriverError) as exc_info:
        host_mod.expand_selectors(manifest, ["all", "perfopt"])
    assert not isinstance(exc_info.value, runner_shared.EmptyStatusSelection)
    msg = str(exc_info.value)
    assert "'all' is a status selector and must be the only selector" in msg
    assert "it was combined with: perfopt." in msg
    assert f"To run every actionable pending IPD, run: {cmd} all." in msg
    assert f"To run only the others, run: {cmd} perfopt." in msg
    assert "No run was started." in msg


@pytest.mark.parametrize(("host_mod", "cmd", "review_cmd"), HOSTS)
def test_case_d_status_token_second_refuses(
    host_mod: Any, cmd: str, review_cmd: str
) -> None:
    manifest = _base_manifest()
    with pytest.raises(runner_shared.DriverError) as exc_info:
        host_mod.expand_selectors(manifest, ["perfopt", "reviews"])
    assert not isinstance(exc_info.value, runner_shared.EmptyStatusSelection)
    msg = str(exc_info.value)
    assert "'reviews' is a status selector and must be the only selector" in msg
    assert "it was combined with: perfopt." in msg
    assert f"{review_cmd} perfopt" in msg
    assert f"{cmd} perfopt --action review" in msg
    assert "No run was started." in msg


@pytest.mark.parametrize(("host_mod", "cmd", "review_cmd"), HOSTS)
def test_case_e_multiple_status_tokens_only_refuse(
    host_mod: Any, cmd: str, review_cmd: str
) -> None:
    del cmd, review_cmd
    manifest = _base_manifest()
    with pytest.raises(runner_shared.DriverError) as exc_info:
        host_mod.expand_selectors(manifest, ["reviews", "all"])
    assert not isinstance(exc_info.value, runner_shared.EmptyStatusSelection)
    msg = str(exc_info.value)
    assert (
        msg
        == "'reviews' is a status selector and must be the only selector. No run was started."
    )


@pytest.mark.parametrize(("host_mod", "cmd", "review_cmd"), HOSTS)
def test_case_f_single_status_selectors_unchanged(
    host_mod: Any, cmd: str, review_cmd: str
) -> None:
    del cmd, review_cmd
    assert host_mod.expand_selectors(_base_manifest(), ["reviews"]) == [
        "aaa111",
        "bbb222",
    ]
    assert host_mod.expand_selectors(_base_manifest(), ["all"]) == [
        "aaa111",
        "bbb222",
    ]


@pytest.mark.parametrize(("host_mod", "cmd", "review_cmd"), HOSTS)
def test_case_g_non_status_multi_selectors_unchanged(
    host_mod: Any, cmd: str, review_cmd: str
) -> None:
    del cmd, review_cmd
    assert host_mod.expand_selectors(_base_manifest(), ["perfopt", "docs"]) == [
        "aaa111",
        "bbb222",
    ]


@pytest.mark.parametrize(("host_mod", "cmd", "review_cmd"), HOSTS)
def test_case_h_exact_set_named_reviews_unchanged(
    host_mod: Any, cmd: str, review_cmd: str
) -> None:
    del cmd, review_cmd
    assert host_mod.expand_selectors(
        _base_manifest(include_reviews_set=True), ["reviews", "perfopt"]
    ) == ["ccc333", "aaa111"]


def _make_perfopt_repo(tmp_path: Path) -> Path:
    repo = copy_template_repo(tmp_path / "repo")
    RecordBuilder(repo).plan(
        id6="aaa111",
        set="perfopt",
        order=1,
        status="to-review",
        slug="speed-up",
        when="2026-11-21",
        title="Speed up hot path",
    )
    return repo


@pytest.mark.parametrize(("host_mod", "cmd", "review_cmd"), HOSTS)
def test_cli_combined_reviews_and_set_refuses_cleanly(
    tmp_path: Path, host_mod: Any, cmd: str, review_cmd: str
) -> None:
    del cmd
    repo = _make_perfopt_repo(tmp_path)
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = host_mod.main(
            ["reviews", "perfopt", "--repo", str(repo), "--prepare-only"]
        )
    combined = out.getvalue() + err.getvalue()
    assert rc == 2, combined
    assert f"{review_cmd} perfopt" in combined, combined
    assert "No IPD plan, Set, or file matching" not in combined, combined
    assert "Ambiguous filename selector" not in combined, combined
    assert not (repo / ".aw" / "records" / "runs").exists()

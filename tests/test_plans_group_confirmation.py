"""Fast in-process behavioral tests for human-mode confirmation on metadata-only plan regroup/rename apply.

Covers IPD 37mag-nev47 (backlog 87riq-keb46): `aw group plans` (without `--rename`) and same-path
`aw rename plans` print `set Set=<set> Order=<NN> on <repo-relative-posix-path>` in human mode,
while preserving `--rename` output, `--json`/`--agent` machine output, and refusal silence.
"""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from agent_workflows import agent_schema, cli
from tests.record_builder import RecordBuilder, assert_field

pytestmark = pytest.mark.core


@pytest.fixture
def temp_plans_repo(tmp_path: Path) -> Path:
    """Create a minimal git repository with seeded child and orchestrator plans."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    builder = RecordBuilder(tmp_path)
    builder.plan(
        id6="aaa000",
        title="Orchestrator plan",
        when="2026-10-01",
        plan_role="orchestrator",
        set="origset",
        order=0,
        slug="orch-demo",
        body="## Goal\n\nOrchestrator goal.",
    )
    builder.plan(
        id6="bbb111",
        title="Child plan one",
        when="2026-10-01",
        plan_role="child",
        set="origset",
        order=1,
        slug="child-one",
        body="## Goal\n\nChild one goal.",
    )
    builder.plan(
        id6="ccc333",
        title="Child plan three",
        when="2026-10-01",
        plan_role="child",
        set="origset",
        order=3,
        slug="child-three",
        body="## Goal\n\nChild three goal.",
    )
    return tmp_path


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    """Invoke `agent_workflows.cli.main` in-process and return `(rc, stdout, stderr)`."""
    buf_out = io.StringIO()
    buf_err = io.StringIO()
    with redirect_stdout(buf_out), redirect_stderr(buf_err):
        rc = cli.main(argv)
    return rc, buf_out.getvalue(), buf_err.getvalue()


def test_single_plan_metadata_only_regroup_prints_confirmation(
    temp_plans_repo: Path,
) -> None:
    """Single-plan metadata-only regroup prints repo-relative confirmation and preserves filename."""
    orig_rel = ".aw/records/plans/pending/20261001-origset-01-bbb111-child-one.ipd.md"
    orig_path = temp_plans_repo / orig_rel
    assert orig_path.is_file()

    rc, out, err = _run_cli(
        [
            "group",
            "plans",
            "bbb111",
            "--set",
            "newset",
            "--apply",
            "--no-commit",
            "--dir",
            str(temp_plans_repo),
        ]
    )
    assert rc == 0, f"stdout={out!r} stderr={err!r}"
    assert out == f"set Set=newset Order=01 on {orig_rel}\n"
    assert str(temp_plans_repo) not in out
    assert orig_path.is_file()
    assert_field(orig_path, "set", "newset")
    assert_field(orig_path, "order", 1)


def test_multi_plan_metadata_only_regroup_preserved_and_explicit_order(
    temp_plans_repo: Path,
) -> None:
    """Multi-plan metadata-only regroup prints one confirmation line per target in order."""
    rel_one = ".aw/records/plans/pending/20261001-origset-01-bbb111-child-one.ipd.md"
    rel_three = (
        ".aw/records/plans/pending/20261001-origset-03-ccc333-child-three.ipd.md"
    )

    # Preserved orders (1 and 3) when --order is omitted.
    rc1, out1, err1 = _run_cli(
        [
            "group",
            "plans",
            "bbb111",
            "ccc333",
            "--set",
            "batchkeep",
            "--apply",
            "--no-commit",
            "--dir",
            str(temp_plans_repo),
        ]
    )
    assert rc1 == 0, f"stdout={out1!r} stderr={err1!r}"
    assert out1 == (
        f"set Set=batchkeep Order=01 on {rel_one}\n"
        f"set Set=batchkeep Order=03 on {rel_three}\n"
    )

    # Sequential renumbering from explicit --order 5.
    rc2, out2, err2 = _run_cli(
        [
            "group",
            "plans",
            "bbb111",
            "ccc333",
            "--set",
            "batchseq",
            "--order",
            "5",
            "--apply",
            "--no-commit",
            "--dir",
            str(temp_plans_repo),
        ]
    )
    assert rc2 == 0, f"stdout={out2!r} stderr={err2!r}"
    assert out2 == (
        f"set Set=batchseq Order=05 on {rel_one}\n"
        f"set Set=batchseq Order=06 on {rel_three}\n"
    )


def test_set_id_normalization_and_order_formatting(temp_plans_repo: Path) -> None:
    """Confirmation line prints kebab-normalized Set ID and 00 / 2-digit / 3-digit Order values."""
    rel_orch = ".aw/records/plans/pending/20261001-origset-00-aaa000-orch-demo.ipd.md"
    rel_child = ".aw/records/plans/pending/20261001-origset-01-bbb111-child-one.ipd.md"

    # Set ID normalization: My_New_Set -> my-new-set
    rc1, out1, err1 = _run_cli(
        [
            "group",
            "plans",
            "bbb111",
            "--set",
            "My_New_Set",
            "--apply",
            "--no-commit",
            "--dir",
            str(temp_plans_repo),
        ]
    )
    assert rc1 == 0, f"stdout={out1!r} stderr={err1!r}"
    assert out1 == f"set Set=my-new-set Order=01 on {rel_child}\n"

    # Orchestrator order formatting: 0 -> Order=00
    rc2, out2, err2 = _run_cli(
        [
            "group",
            "plans",
            "aaa000",
            "--set",
            "orchset",
            "--apply",
            "--no-commit",
            "--dir",
            str(temp_plans_repo),
        ]
    )
    assert rc2 == 0, f"stdout={out2!r} stderr={err2!r}"
    assert out2 == f"set Set=orchset Order=00 on {rel_orch}\n"

    # Three-digit order formatting: 105 -> Order=105
    rc3, out3, err3 = _run_cli(
        [
            "group",
            "plans",
            "bbb111",
            "--set",
            "highord",
            "--order",
            "105",
            "--apply",
            "--no-commit",
            "--dir",
            str(temp_plans_repo),
        ]
    )
    assert rc3 == 0, f"stdout={out3!r} stderr={err3!r}"
    assert out3 == f"set Set=highord Order=105 on {rel_child}\n"


def test_rename_control_prints_only_renamed_line(temp_plans_repo: Path) -> None:
    """Regrouping with --rename changes the path and prints renamed line without set Set=."""
    src_rel = ".aw/records/plans/pending/20261001-origset-01-bbb111-child-one.ipd.md"
    dst_rel = ".aw/records/plans/pending/20261001-renameset-01-bbb111-child-one.ipd.md"

    rc, out, err = _run_cli(
        [
            "group",
            "plans",
            "bbb111",
            "--set",
            "renameset",
            "--rename",
            "--apply",
            "--no-commit",
            "--dir",
            str(temp_plans_repo),
        ]
    )
    assert rc == 0, f"stdout={out!r} stderr={err!r}"
    assert f"renamed {src_rel} -> {dst_rel}\n" in out
    assert "set Set=" not in out


def test_same_path_rename_plans_prints_confirmation(temp_plans_repo: Path) -> None:
    """Running aw rename plans when target filename matches existing prints set Set=... confirmation."""
    rel_path = ".aw/records/plans/pending/20261001-origset-01-bbb111-child-one.ipd.md"

    rc, out, err = _run_cli(
        [
            "rename",
            "plans",
            "bbb111",
            "--apply",
            "--no-commit",
            "--dir",
            str(temp_plans_repo),
        ]
    )
    assert rc == 0, f"stdout={out!r} stderr={err!r}"
    assert out == f"set Set=origset Order=01 on {rel_path}\n"


def test_machine_modes_json_and_agent_uncontaminated(temp_plans_repo: Path) -> None:
    """--json and --agent emit valid machine payloads with no human set Set= prose."""
    # --json mode
    rc_json, out_json, err_json = _run_cli(
        [
            "group",
            "plans",
            "bbb111",
            "--set",
            "machjson",
            "--apply",
            "--no-commit",
            "--json",
            "--dir",
            str(temp_plans_repo),
        ]
    )
    assert rc_json == 0, f"stdout={out_json!r} stderr={err_json!r}"
    assert "set Set=" not in out_json
    payload = json.loads(out_json)
    assert payload["schema"] == "aw.agent/v1"
    assert payload["status"] == "clean"
    assert len(payload["changes"]) >= 1
    assert payload["changes"][0]["kind"] == "update"
    assert payload["changes"][0]["applied"] is True

    # --agent mode
    rc_agent, out_agent, err_agent = _run_cli(
        [
            "group",
            "plans",
            "bbb111",
            "--set",
            "machagent",
            "--apply",
            "--no-commit",
            "--agent",
            "--dir",
            str(temp_plans_repo),
        ]
    )
    assert rc_agent == 0, f"stdout={out_agent!r} stderr={err_agent!r}"
    assert "set Set=" not in out_agent
    non_blank = [ln.strip() for ln in out_agent.splitlines() if ln.strip()]
    assert len(non_blank) == 1
    rec = json.loads(non_blank[0])
    agent_schema.assert_valid_agent_record(rec)
    assert rec["applied"] is True
    assert rec["outcome"] == "clean"


def test_refusal_path_prints_no_confirmation(temp_plans_repo: Path) -> None:
    """Refused regroup (child at Order 0 without override) exits 2 and prints no confirmation."""
    rc, out, err = _run_cli(
        [
            "group",
            "plans",
            "bbb111",
            "--set",
            "badset",
            "--order",
            "0",
            "--apply",
            "--no-commit",
            "--dir",
            str(temp_plans_repo),
        ]
    )
    assert rc == 2, f"stdout={out!r} stderr={err!r}"
    assert "set Set=" not in out
    assert "set Set=" not in err

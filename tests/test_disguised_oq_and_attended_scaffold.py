"""Behavioral tests for IPD-Q502 disguised Open Questions, `aw ipd scaffold --attended`,
`aw ipd board` attended orchestrator visibility, and `aw backlog set blocked` gate-ref output.
"""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from agent_workflows import artifact_meta, cli, ipd_lint, runner_shared

pytestmark = pytest.mark.core


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )


def _init_meta_v2_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "commit.gpgsign", "false")
    _git(repo, "branch", "-M", "main")
    (repo / ".gitignore").write_text(".aw/state/\n.aw/worktrees/\n", encoding="utf-8")
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"schema_version": 2, "metadata_schema": 2}, indent=2) + "\n",
        encoding="utf-8",
    )
    for sub in (
        ".aw/records/meta",
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/backlog/open",
        ".aw/records/backlog/done",
        ".aw/records/specs/approved",
    ):
        (repo / sub).mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    return repo


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _make_plan_text(
    *,
    id6: str = "12dis-oq111",
    date_str: str = "2026-12-08",
    gate_prose: str,
    oq_section: str = "No open questions.",
    attended_line: str = "",
) -> str:
    att = f"\n- Attended: {attended_line}" if attended_line else ""
    return f"""# IPD: Sample plan

- Id: {id6}
- Date: {date_str}
- Kind: child
- Set: sample
- Order: 1
- Author: agent/test
- Status: to-review
- Priority: medium
- Work-Kind: feature
- Scope-Paths: README.md
- Item-Dependencies: none
- Highest E allocated: 01{att}

## Goal

Deliver the sample behavior cleanly.

## Detailed Implementation Checklist (TODO)

- [ ] E-01 Update README.md.
  - Depends on: none
  - Expected outcome: README.md updated.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Standard repo conventions apply.

## Findings

No findings.

## Proposed changes (ordered, validatable)

Update README.md.

## Deferred / out of scope (with reason)

None.

## Scope check

- Over-scope: none.
- Under-scope: none.

## Required tests / validation

Run unit tests.

## Spec / documentation sync

N/A.

## Open questions

{oq_section}

## Validation and cross-check (verify before reporting done)

- [ ] V-01 validates E-01
  - Required evidence: Paste `git diff README.md`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: single small change.

{gate_prose}
"""


@pytest.mark.parametrize(
    "gate_prose",
    [
        "Execute Path A if the owner supplies licensed replacement photos, or Path B if the owner signs a staging-retention disposition; if neither is provided, stop immediately.",
        "Execute an attended screen-reader pass or record an explicit owner-signed R06 risk acceptance; otherwise stop immediately.",
        "Execute only after owner selection of optional providers and credentials, or explicit production release authorization, or dated written counsel sign-off; otherwise stop immediately.",
    ],
)
def test_ipd_lint_flags_disguised_human_gates_and_clears_on_oq_or_attended(
    gate_prose: str,
) -> None:
    bad_text = _make_plan_text(gate_prose=gate_prose)
    res_bad = ipd_lint.lint_text(bad_text, checkpoint="author")
    codes_bad = [d.code for d in res_bad.diagnostics]
    assert ipd_lint.C_DISGUISED_OQ in codes_bad

    # Adding a Blocking: yes OQ-* item clears IPD-Q502 (surfaces IPD-Q501 until answered).
    oq_block = """### OQ-01: Which path or sign-off should apply?

- Blocking: yes
- Status: open
- Owner: maintainer
- Resolution or deferral rationale: Needs human decision before execution."""
    with_oq_text = _make_plan_text(gate_prose=gate_prose, oq_section=oq_block)
    res_oq = ipd_lint.lint_text(with_oq_text, checkpoint="author")
    codes_oq = [d.code for d in res_oq.diagnostics]
    assert ipd_lint.C_DISGUISED_OQ not in codes_oq
    assert ipd_lint.C_OQ in codes_oq

    # Setting Attended: required clears IPD-Q502 as well.
    with_att_text = _make_plan_text(gate_prose=gate_prose, attended_line="required")
    res_att = ipd_lint.lint_text(with_att_text, checkpoint="author")
    codes_att = [d.code for d in res_att.diagnostics]
    assert ipd_lint.C_DISGUISED_OQ not in codes_att


def test_ipd_lint_does_not_false_positive_on_standard_approval_gate_or_pre_cutover() -> (
    None
):
    normal_text = _make_plan_text(
        gate_prose=(
            "Execute only after human approval. Commit only scoped changes with "
            "`aw commit`. Do not push."
        )
    )
    res_normal = ipd_lint.lint_text(normal_text, checkpoint="author")
    assert ipd_lint.C_DISGUISED_OQ not in [d.code for d in res_normal.diagnostics]

    # Pre-cutover plan is grandfathered.
    old_text = _make_plan_text(
        date_str="2026-11-01",
        gate_prose="Execute Path A if owner supplies X, or Path B if owner signs Y; if neither is provided, stop immediately.",
    )
    res_old = ipd_lint.lint_text(old_text, checkpoint="author")
    assert ipd_lint.C_DISGUISED_OQ not in [d.code for d in res_old.diagnostics]


def test_ipd_scaffold_attended_required_and_board_orchestrator_visibility(
    tmp_path: Path,
) -> None:
    repo = _init_meta_v2_repo(tmp_path, "scaffold_attended")
    ctx = artifact_meta.legacy_context(repo)

    # Invalid --attended value refuses with exit 2.
    rc_bad, _, _ = _run_cli(
        [
            "ipd",
            "scaffold",
            "--dir",
            str(repo),
            "--plan-role",
            "child",
            "--title",
            "Bad attended",
            "--set",
            "attset",
            "--order",
            "1",
            "--priority",
            "medium",
            "--work-kind",
            "feature",
            "--author",
            "agent/test",
            "--attended",
            "optional",
            "--apply",
        ]
    )
    assert rc_bad == 2

    # Dry-run writes nothing.
    rc_dry, out_dry, _ = _run_cli(
        [
            "ipd",
            "scaffold",
            "--dir",
            str(repo),
            "--plan-role",
            "child",
            "--title",
            "Interactive screen reader check",
            "--set",
            "attset",
            "--order",
            "1",
            "--priority",
            "high",
            "--work-kind",
            "feature",
            "--author",
            "agent/test",
            "--scope-paths",
            "README.md",
            "--attended",
            "required",
        ]
    )
    assert rc_dry == 0
    assert not list((repo / ".aw/records/plans/pending").glob("*.ipd.md"))

    # Apply child with --attended required and orchestrator (order 0).
    rc_c, out_c, _ = _run_cli(
        [
            "ipd",
            "scaffold",
            "--dir",
            str(repo),
            "--plan-role",
            "child",
            "--title",
            "Interactive screen reader check",
            "--set",
            "attset",
            "--order",
            "1",
            "--priority",
            "high",
            "--work-kind",
            "feature",
            "--author",
            "agent/test",
            "--scope-paths",
            "README.md",
            "--attended",
            "required",
            "--apply",
        ]
    )
    assert rc_c == 0, out_c
    rc_o, out_o, _ = _run_cli(
        [
            "ipd",
            "scaffold",
            "--dir",
            str(repo),
            "--plan-role",
            "orchestrator",
            "--title",
            "Coordinate attended set",
            "--set",
            "attset",
            "--order",
            "0",
            "--priority",
            "high",
            "--work-kind",
            "feature",
            "--author",
            "agent/test",
            "--scope-paths",
            "README.md",
            "--apply",
        ]
    )
    assert rc_o == 0, out_o

    child_files = list(
        (repo / ".aw/records/plans/pending").glob("*-attset-01-*.ipd.md")
    )
    assert len(child_files) == 1
    child_id6 = artifact_meta.file_id6(child_files[0])
    st = artifact_meta.read(child_id6, project_context=ctx)
    assert st is not None
    assert st.fields.get("attended") == "required"

    # `aw check meta` is clean.
    rc_meta, _, _ = _run_cli(["check", "meta", "--dir", str(repo), "--agent"])
    assert rc_meta == 0

    # `aw ipd board` surfaces both `[attended]` on child and `[waits-attended: <child_id6>]` on orchestrator.
    rc_b, out_b, _ = _run_cli(["ipd", "board", "--dir", str(repo), "--no-color"])
    assert rc_b == 0
    assert "[attended]" in out_b
    assert f"[waits-attended: {child_id6}]" in out_b

    # `aw ipd board --json` exposes `attended_waiting_on` and `--no-attended` hides both.
    rc_bj, out_bj, _ = _run_cli(["ipd", "board", "--dir", str(repo), "--json"])
    assert rc_bj == 0
    payload = json.loads(out_bj)
    plans = payload["data"]["plans"]
    orch_rows = [p for p in plans if "-attset-00-" in p["path"]]
    assert len(orch_rows) == 1
    assert orch_rows[0]["attended_waiting_on"] == [child_id6]

    rc_noatt, out_noatt, _ = _run_cli(
        ["ipd", "board", "--dir", str(repo), "--attended", "--json"]
    )
    assert rc_noatt == 0
    att_plans = json.loads(out_noatt)["data"]["plans"]
    assert len(att_plans) == 1
    assert att_plans[0]["attended"] == "required"


def test_backlog_set_blocked_gate_ref_update_prints_new_ref_and_updated(
    tmp_path: Path,
) -> None:
    repo = _init_meta_v2_repo(tmp_path, "backlog_gate_ref")
    rc_new, out_new, _ = _run_cli(
        [
            "backlog",
            "new",
            "--dir",
            str(repo),
            "--summary",
            "Await counsel decision",
            "--slug",
            "counsel-decision",
            "--priority",
            "high",
            "--kind",
            "feature",
            "--apply",
        ]
    )
    assert rc_new == 0, out_new
    bk_files = list((repo / ".aw/records/backlog/open").glob("*.backlog.md"))
    assert len(bk_files) == 1
    bk_id6 = artifact_meta.file_id6(bk_files[0])

    # Initial transition open -> blocked with old-ref.
    rc_1, out_1, _ = _run_cli(
        [
            "backlog",
            "set",
            "blocked",
            bk_id6,
            "--dir",
            str(repo),
            "--gate-kind",
            "external",
            "--gate-ref",
            "old-owner-ref",
            "--yes",
            "--no-commit",
            "--no-color",
        ]
    )
    assert rc_1 == 0, out_1
    assert "[external:old-owner-ref]" in out_1

    # Same-status blocked -> blocked with a NEW gate_ref must print `updated` and the NEW gate_ref.
    rc_2, out_2, _ = _run_cli(
        [
            "backlog",
            "set",
            "blocked",
            bk_id6,
            "--dir",
            str(repo),
            "--gate-kind",
            "external",
            "--gate-ref",
            "new-counsel-ref",
            "--yes",
            "--no-commit",
            "--no-color",
        ]
    )
    assert rc_2 == 0, out_2
    assert "[external:new-counsel-ref]" in out_2
    assert "[external:old-owner-ref]" not in out_2
    assert "updated" in out_2
    assert "unchanged" not in out_2

    # Repeating the identical gate_ref with no new message reports unchanged.
    rc_3, out_3, _ = _run_cli(
        [
            "backlog",
            "set",
            "blocked",
            bk_id6,
            "--dir",
            str(repo),
            "--gate-kind",
            "external",
            "--gate-ref",
            "new-counsel-ref",
            "--yes",
            "--no-commit",
            "--no-color",
        ]
    )
    assert rc_3 == 0, out_3
    assert "[external:new-counsel-ref]" in out_3
    assert "unchanged" in out_3


def test_plan_production_prompts_include_blunt_oq_and_attended_contract(
    tmp_path: Path,
) -> None:
    repo = _init_meta_v2_repo(tmp_path, "plan_prompt")
    bk_path = (
        repo / ".aw/records/backlog/open/20261208-demo-01-55abc-def12-demo.backlog.md"
    )
    bk_path.write_text("# Backlog: Demo\n", encoding="utf-8")
    bk_prompt = runner_shared.build_backlog_production_prompt(
        {"id6": "55abc-def12"},
        {"run_id": "r1"},
        tmp_path,
        bk_path,
        repo,
    )

    spec_approved_path = (
        repo
        / ".aw/records/specs/approved/20261208-demo-01-66abc-def12-demo-approved.spec.md"
    )
    spec_approved_path.write_text(
        "# Spec: Approved Demo\n\n- Id: 66abc-def12\n- Status: approved\n",
        encoding="utf-8",
    )
    spec_approved_prompt = runner_shared.build_spec_production_prompt(
        {"id6": "66abc-def12", "initial_status": "approved"},
        {"run_id": "r1"},
        tmp_path,
        spec_approved_path,
        repo,
    )

    spec_impl_dir = repo / ".aw/records/specs/implementing"
    spec_impl_dir.mkdir(parents=True, exist_ok=True)
    spec_impl_path = spec_impl_dir / "20261208-demo-02-77abc-def12-demo-impl.spec.md"
    spec_impl_path.write_text(
        "# Spec: Implementing Demo\n\n- Id: 77abc-def12\n- Status: implementing\n",
        encoding="utf-8",
    )
    spec_impl_prompt = runner_shared.build_spec_production_prompt(
        {"id6": "77abc-def12", "initial_status": "implementing"},
        {"run_id": "r1"},
        tmp_path,
        spec_impl_path,
        repo,
    )

    for label, prompt in (
        ("backlog", bk_prompt),
        ("spec-approved", spec_approved_prompt),
        ("spec-implementing", spec_impl_prompt),
    ):
        assert "IPD-Q502" in prompt, label
        assert "aw oq add <id6> --from-json <FILE|->" in prompt, label
        assert "blocking: true" in prompt, label
        assert "aw.question/v2" in prompt, label
        assert "- Blocking: yes" not in prompt, label
        assert "--attended required" in prompt, label

"""Behavioral regression tests for post-split orchestrator readiness and retirement.

Reproduces the `review_split.apply_split_graph_and_retire` scenario where an Order-N child of a
parent Set (`clientpaths`) is split into a replacement Set (`cpathpub`, Order-00 orchestrator +
children):
- The retired child moves to `.aw/records/plans/superseded/` with `status: superseded` while
  retaining its original Set (`clientpaths`) and Order-N filename.
- Row N of the parent orchestrator's `## Child IPDs` table is updated to explicitly reference the
  replacement Set's Order-00 orchestrator id6.

Verifies:
1. Before the replacement Set reaches `executed`:
   - `orchestrator_readiness.review_readiness` resolves Row N by its declared id6 rather than
     pulling in the retired same-order file (zero `CODE_CHILD_TERMINAL` findings).
   - `aw ipd coverage` (`run_coverage` / `review_readiness(..., ask=True)`) and `aw ipd set`
     succeed cleanly on the parent orchestrator.
   - `runner_shared.evaluate_set_retirement` refuses premature retirement while the replacement
     Set orchestrator is still non-terminal (`RETIRE_REFUSED_UNFINISHED_CHILDREN`).
   - If the replacement Set orchestrator is `draft`, `review_readiness` reports `CODE_CHILD_STATUS`
     against the replacement id6 (not the retired original).
2. After the replacement Set reaches `executed`:
   - `review_readiness`, `aw ipd coverage`, `aw ipd set approved`, `evaluate_set_retirement`, and
     automatic runner retirement (`dispatch_orchestrator` -> `retire_orchestrator`) all succeed
     cleanly, moving the parent orchestrator to `.aw/records/plans/executed/`.
3. Fail-closed invariants preserved:
   - If the retired child genuinely remains named in `## Child IPDs` by `id6`, `CODE_CHILD_TERMINAL`
     still fires.
   - If `## Child IPDs` uses an order-only table (no `Id` column) and no active replacement exists
     at that order, `CODE_CHILD_TERMINAL` still fires.
   - If the declared replacement id6 is itself retired (`superseded` or `not-executed`),
     `CODE_CHILD_TERMINAL` fires against that replacement id6.
   - If the declared replacement id6 does not exist on disk, `CODE_CHILD_UNAUTHORED` fires (not
     silently masked by the retired same-order file).
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows import (
    artifact_meta,
    coverage_record,
    ipd_lifecycle,
    orchestrator_readiness as readiness,
    review_split,
    runner_shared as rs,
    split_coverage,
    status_set,
)
from tests.record_builder import RecordBuilder


def _init_repo(tmp_dir: Path) -> Path:
    repo = tmp_dir.resolve()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
    )
    for sub in ("pending", "executed", "superseded", "not-executed"):
        (repo / ".aw" / "records" / "plans" / sub).mkdir(parents=True, exist_ok=True)
    return repo


def _commit(repo: Path, msg: str) -> None:
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", msg], cwd=repo, check=True)


def _child_body(*, executed: bool = False) -> str:
    if executed:
        e_block = (
            "- [x] E-01 Implement the module behavior.\n"
            "  - Depends on: none\n"
            "  - Expected outcome: module behavior works.\n"
            "  - Execution state: performed"
        )
        v_block = (
            "- [x] V-01 validates E-01\n"
            "  - Required evidence: paste pytest pass output.\n"
            "  - Observed evidence: 1 passed in 0.05s.\n"
            "  - Result: pass"
        )
    else:
        e_block = (
            "- [ ] E-01 Implement the module behavior.\n"
            "  - Depends on: none\n"
            "  - Expected outcome: module behavior works.\n"
            "  - Execution state: pending"
        )
        v_block = (
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: paste pytest pass output.\n"
            "  - Observed evidence:\n"
            "  - Result: pending"
        )
    return "\n".join(
        [
            "## Goal",
            "",
            "Implement one focused slice cleanly.",
            "",
            "## Detailed Implementation Checklist (TODO)",
            "",
            e_block,
            "",
            "## Project conventions discovered (Step 0)",
            "",
            "- Behavioral tests assert observable outcomes.",
            "",
            "## Findings",
            "",
            "| Area | State | Change |",
            "|---|---|---|",
            "| Demo | Missing | Implement |",
            "",
            "## Proposed changes (ordered, validatable)",
            "",
            "1. Implement helper in `src/demo.py`.",
            "",
            "## Deferred / out of scope (with reason)",
            "",
            "- None.",
            "",
            "## Scope check",
            "",
            "- Over-scope: none.",
            "- Under-scope: none.",
            "",
            "## Required tests / validation",
            "",
            "- `python3 -m pytest tests/test_demo.py`",
            "",
            "## Spec / documentation sync",
            "",
            "- None.",
            "",
            "## Open questions",
            "",
            "- None.",
            "",
            "## Validation and cross-check (verify before reporting done)",
            "",
            v_block,
            "",
            "## Approval and execution gate",
            "",
            "- Size assessment: standard",
            "- Cohesion rationale: not required",
        ]
    )


def _orch_body(
    child_rows: list[tuple[int, str, str]],
    *,
    include_id_col: bool = True,
    executed: bool = False,
) -> str:
    e_lines: list[str] = []
    v_lines: list[str] = []
    if include_id_col:
        table_lines = [
            "| Order | Id | File | What it does | Depends on |",
            "|---|---|---|---|---|",
        ]
    else:
        table_lines = [
            "| Order | File | What it does | Depends on |",
            "|---|---|---|---|",
        ]
    for idx, (order, cid, fname) in enumerate(child_rows, start=1):
        chk = "x" if executed else " "
        exec_st = "performed" if executed else "pending"
        obs = f"verified `{cid}` in executed/" if executed else ""
        res = "pass" if executed else "pending"
        e_lines.extend(
            [
                f"- [{chk}] E-{idx:02d} CONFIRM {cid} REACHED executed",
                "  - Depends on: none",
                f"  - Expected outcome: `{cid}` is under `.aw/records/plans/executed/`.",
                f"  - Execution state: {exec_st}",
                "",
            ]
        )
        v_lines.extend(
            [
                f"- [{chk}] V-{idx:02d} validates E-{idx:02d}",
                f"  - Required evidence: paste path of executed `{cid}`.",
                f"  - Observed evidence: {obs}" if obs else "  - Observed evidence:",
                f"  - Result: {res}",
                "",
            ]
        )
        if include_id_col:
            table_lines.append(
                f"| {order:02d} | `{cid}` | `{fname}` | Child slice {order:02d}. | none |"
            )
        else:
            table_lines.append(
                f"| {order:02d} | `{fname}` | Child slice {order:02d}. | none |"
            )
    return "\n".join(
        [
            "## Goal",
            "",
            "Coordinate Set execution across children.",
            "",
            "## Detailed Implementation Checklist (TODO)",
            "",
            *e_lines,
            "## Child IPDs, sequence, and dependencies",
            "",
            *table_lines,
            "",
            "## Completion criteria (the whole Set is done only when)",
            "",
            "- Every child plan reaches `executed`.",
            "",
            "## Cross-IPD validation",
            "",
            "- Run `python3 -m pytest`.",
            "",
            "## Deferred / out of scope (with reason)",
            "",
            "- None.",
            "",
            "## Scope check",
            "",
            "- Over-scope: none.",
            "- Under-scope: none.",
            "",
            "## Required tests / validation",
            "",
            "- `python3 -m pytest`",
            "",
            "## Open questions",
            "",
            "- None.",
            "",
            "## Validation and cross-check (verify before reporting the Set complete)",
            "",
            *v_lines,
            "## Approval and execution gate",
            "",
            "- Execute only after explicit approval.",
        ]
    )


def _create_plan(
    repo: Path,
    *,
    id6: str,
    setid: str,
    order: int,
    kind: str,
    status: str,
    directory: str,
    slug: str,
    body: str,
) -> Path:
    p = Path(
        RecordBuilder(repo).plan(
            id6=id6,
            plan_role=kind,
            title=f"Plan {id6}",
            slug=slug,
            when="2026-12-10",
            set=setid,
            order=order,
            status=status,
            readiness=None,
            disposition=directory,
            priority="medium",
            work_kind="chore",
            author="tester",
            scope_paths="none" if kind == "orchestrator" else "src/demo.py",
            item_dependencies="none",
            approval="2026-12-10, human approved"
            if status in ("approved", "executed")
            else None,
            history=[f"- 2026-12-10 {status} (tester): created."],
            raw_fields={
                "Concern": "test concern.",
                "Scope": "test scope.",
                "Highest E allocated": "03" if kind == "orchestrator" else "01",
            },
            body=body,
        )
    )
    if status in ("reviewed", "approved", "executed"):
        ctx = artifact_meta.legacy_context(repo)
        artifact_meta.append(
            id6,
            [
                {
                    "op": "review",
                    "round": 1,
                    "review_kind": "gate",
                    "verdict": "APPROVE",
                    "readiness": "go-pending-approval",
                }
            ],
            project_context=ctx,
            actor={"tool": "opencode"},
        )
    return p


def _setup_split_scenario(
    repo: Path,
    *,
    parent_status: str = "to-review",
    replacement_orch_status: str = "to-review",
    replacement_child_status: str = "to-review",
    rewrite_parent_row: bool = True,
    include_id_col: bool = True,
) -> dict[str, Path]:
    """Create parent Set `clientpaths` (Orders 01..03) and split Order 03 via `apply_split_graph_and_retire`."""
    ch1 = _create_plan(
        repo,
        id6="chd001",
        setid="clientpaths",
        order=1,
        kind="child",
        status="executed",
        directory="executed",
        slug="slice-one",
        body=_child_body(executed=True),
    )
    ch2 = _create_plan(
        repo,
        id6="chd002",
        setid="clientpaths",
        order=2,
        kind="child",
        status="executed",
        directory="executed",
        slug="slice-two",
        body=_child_body(executed=True),
    )
    orig_ch3 = _create_plan(
        repo,
        id6="74tew-mob46",
        setid="clientpaths",
        order=3,
        kind="child",
        status="to-review",
        directory="pending",
        slug="large-slice-three",
        body=_child_body(executed=False),
    )
    parent = _create_plan(
        repo,
        id6="par001",
        setid="clientpaths",
        order=0,
        kind="orchestrator",
        status=parent_status,
        directory="pending",
        slug="clientpaths-orch",
        body=_orch_body(
            [
                (1, "chd001", ch1.name),
                (2, "chd002", ch2.name),
                (3, "74tew-mob46", orig_ch3.name),
            ],
            include_id_col=include_id_col,
        ),
    )
    coverage_record.write(parent, "pass", model="fixture", tool="test")
    _commit(repo, "chore: initial clientpaths Set")

    # Author replacement Set `cpathpub` (Order-00 orchestrator `29bum-zag71` + child `rep001`)
    rep_child = _create_plan(
        repo,
        id6="rep001",
        setid="cpathpub",
        order=1,
        kind="child",
        status=replacement_child_status,
        directory="pending",
        slug="pub-slice-one",
        body=_child_body(executed=False),
    )
    rep_orch = _create_plan(
        repo,
        id6="29bum-zag71",
        setid="cpathpub",
        order=0,
        kind="orchestrator",
        status=replacement_orch_status,
        directory="pending",
        slug="cpathpub-orch",
        body=_orch_body([(1, "rep001", rep_child.name)]),
    )
    coverage_record.write(rep_orch, "pass", model="fixture", tool="test")

    # Run the REAL apply_split_graph_and_retire to retire 74tew-mob46 -> superseded/
    split_res = review_split.apply_split_graph_and_retire(
        repo,
        "74tew-mob46",
        "cpathpub",
        [rep_orch, rep_child],
        "29bum-zag71",
        actor="review-split",
        coverage_evidence=split_coverage.SplitCoverageEvidence(
            answer="covered",
            original_id6="74tew-mob46",
            original_digest=split_coverage.original_digest(
                orig_ch3.read_text(encoding="utf-8")
            ),
            host="oc",
            detail="SPLIT: PRESERVES ORIGINAL",
        ),
    )
    superseded_path = repo / split_res.superseded_path
    assert superseded_path.is_file()

    if rewrite_parent_row:
        updated_body = _orch_body(
            [
                (1, "chd001", ch1.name),
                (2, "chd002", ch2.name),
                (3, "29bum-zag71", rep_orch.name),
            ],
            include_id_col=include_id_col,
        )
        # Preserve front-matter + title header and replace body sections
        cur_text = parent.read_text(encoding="utf-8")
        marker = "## Goal"
        prefix = cur_text[: cur_text.index(marker)]
        parent.write_text(prefix + updated_body + "\n", encoding="utf-8")

    _commit(repo, "chore: split 74tew-mob46 into Set cpathpub")
    return {
        "parent": parent,
        "ch1": ch1,
        "ch2": ch2,
        "superseded": superseded_path,
        "rep_orch": rep_orch,
        "rep_child": rep_child,
    }


def _mark_plan_executed(repo: Path, plan_path: Path, id6: str) -> Path:
    """Move a pending plan to executed/ and record status=executed in its metadata log."""
    dest = repo / ".aw" / "records" / "plans" / "executed" / plan_path.name
    plan_path.rename(dest)
    text = (
        dest.read_text(encoding="utf-8")
        .replace("status: to-review", "status: executed", 1)
        .replace("status: reviewed", "status: executed", 1)
        .replace("status: approved", "status: executed", 1)
    )
    dest.write_text(text, encoding="utf-8")
    ctx = artifact_meta.legacy_context(repo)
    st = artifact_meta.read(id6, project_context=ctx)
    cur_status = st.status or "to-review"
    ops: list[dict[str, object]] = []
    if cur_status in ("draft", "to-review"):
        ops.append(
            {
                "op": "transition",
                "from": cur_status,
                "to": "reviewed",
                "message": "reviewed in test",
            }
        )
        cur_status = "reviewed"
    ops.extend(
        [
            {
                "op": "transition",
                "from": cur_status,
                "to": "executed",
                "message": "executed in test",
            },
            {
                "op": "finalize",
                "changed_paths": [],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": [],
                "turns": [],
            },
            {
                "op": "set",
                "fields": {"path": dest.relative_to(repo).as_posix()},
            },
        ]
    )
    artifact_meta.append(
        id6,
        ops,
        project_context=ctx,
        actor={"tool": "test"},
    )
    artifact_meta.drop_scan_freshness()
    return dest


class TestPostSplitOrchestratorReadiness(unittest.TestCase):
    """End-to-end tests reproducing apply_split_graph_and_retire on an Order-N child."""

    def test_before_replacement_executes_readiness_coverage_set_pass_and_retirement_waits(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            fx = _setup_split_scenario(
                repo,
                parent_status="to-review",
                replacement_orch_status="to-review",
                replacement_child_status="to-review",
                rewrite_parent_row=True,
            )
            parent = fx["parent"]

            # 1. aw ipd coverage (review_readiness with ask=True) passes and writes coverage
            def fake_pass_asker(*_a, **_kw):
                return rs.PROBE_ANSWER_NO_EXECUTIONS, "fixture-model"

            res_cov = readiness.review_readiness(
                repo, parent, ask=True, asker=fake_pass_asker, suppress_commit=True
            )
            self.assertTrue(
                res_cov.ready,
                f"expected ready=True, got findings: {res_cov.findings}",
            )
            self.assertEqual(res_cov.findings, ())
            self.assertTrue(res_cov.written)

            # 2. Deterministic review_readiness(ask=False) passes with zero child-terminal-status
            res_det = readiness.review_readiness(repo, parent, ask=False)
            self.assertTrue(res_det.ready, f"unexpected findings: {res_det.findings}")
            self.assertNotIn(
                readiness.CODE_CHILD_TERMINAL, [f.code for f in res_det.findings]
            )

            # 3. `aw ipd set reviewed` on parent orchestrator passes cleanly
            _commit(repo, "chore: record coverage on par001")
            rc = status_set.run_set_command(
                ["reviewed", "par001"],
                scoped_type="plans",
                repo_root=repo,
                args=argparse.Namespace(
                    message="reviewed post-split orchestrator",
                    actor="tester",
                    yes=True,
                    no_commit=True,
                    dry_run=False,
                    agent=False,
                    json=False,
                    quiet=True,
                    _verb_label="aw ipd set",
                ),
            )
            self.assertEqual(rc, 0)

            # 4. evaluate_set_retirement MUST NOT retire par001 before 29bum-zag71 executes
            ret_before = rs.evaluate_set_retirement(repo, "clientpaths")
            self.assertFalse(ret_before.eligible)
            self.assertEqual(ret_before.reason, rs.RETIRE_REFUSED_UNFINISHED_CHILDREN)
            self.assertIn("29bum-zag71", ret_before.detail)

    def test_before_replacement_ready_draft_replacement_flags_replacement_id6(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            fx = _setup_split_scenario(
                repo,
                parent_status="to-review",
                replacement_orch_status="draft",
                replacement_child_status="to-review",
                rewrite_parent_row=True,
            )
            parent = fx["parent"]
            coverage_record.write(parent, "pass", model="fixture", tool="test")

            res = readiness.review_readiness(repo, parent, ask=False)
            self.assertFalse(res.ready)
            codes = [(f.code, f.subject) for f in res.findings]
            self.assertIn((readiness.CODE_CHILD_STATUS, "29bum-zag71"), codes)
            self.assertNotIn(
                readiness.CODE_CHILD_TERMINAL, [f.code for f in res.findings]
            )

    def test_after_replacement_executes_coverage_set_and_automatic_retirement_succeed(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            fx = _setup_split_scenario(
                repo,
                parent_status="reviewed",
                replacement_orch_status="to-review",
                replacement_child_status="to-review",
                rewrite_parent_row=True,
            )
            parent = fx["parent"]

            # Execute the replacement Set (child + Order-00 orchestrator 29bum-zag71)
            _mark_plan_executed(repo, fx["rep_child"], "rep001")
            _mark_plan_executed(repo, fx["rep_orch"], "29bum-zag71")
            _commit(repo, "chore: execute replacement Set cpathpub")

            # 1. `aw ipd coverage` passes cleanly
            def fake_pass_asker(*_a, **_kw):
                return rs.PROBE_ANSWER_NO_EXECUTIONS, "fixture-model"

            with mock.patch.object(
                readiness,
                "review_readiness",
                wraps=readiness.review_readiness,
            ):
                res_cov = readiness.review_readiness(
                    repo, parent, ask=True, asker=fake_pass_asker, suppress_commit=True
                )
            self.assertTrue(res_cov.ready, f"unexpected findings: {res_cov.findings}")
            self.assertEqual(res_cov.findings, ())
            _commit(repo, "chore: commit refreshed coverage")

            # 2. `aw ipd set approved par001 --by-human` passes cleanly
            rc = status_set.run_set_command(
                ["approved", "par001"],
                scoped_type="plans",
                repo_root=repo,
                args=argparse.Namespace(
                    message="approve post-split orchestrator",
                    actor="human",
                    by_human=True,
                    yes=True,
                    no_commit=True,
                    dry_run=False,
                    agent=False,
                    json=False,
                    quiet=True,
                    _verb_label="aw ipd set",
                ),
            )
            self.assertEqual(rc, 0)
            _commit(repo, "chore: approve par001")

            # 3. evaluate_set_retirement is now eligible and names both 29bum-zag71 and 74tew-mob46
            ret_after = rs.evaluate_set_retirement(repo, "clientpaths")
            self.assertTrue(ret_after.eligible, f"refused: {ret_after.detail}")
            self.assertEqual(ret_after.reason, rs.RETIRE_ELIGIBLE)
            self.assertIn("29bum-zag71", ret_after.detail)
            self.assertIn("74tew-mob46", ret_after.detail)

            # 4. Automatic runner retirement via dispatch_orchestrator retires par001 -> executed/
            run_dir = repo / ".aw" / "records" / "runs" / "run-test-retire-split"
            run_dir.mkdir(parents=True, exist_ok=True)
            item = {
                "position": 1,
                "id6": "par001",
                "setid": "clientpaths",
                "configured_file": parent.relative_to(repo).as_posix(),
                "artifact_type": "ipd",
                "kind": "orchestrator",
                "action": "orchestrate",
                "status": "queued",
                "attempts": [],
            }
            state = {
                "run_id": "run-test-retire-split",
                "repo": str(repo),
                "options": {"model": "test-model"},
                "queue": [item],
            }
            disp = rs.dispatch_orchestrator_item(
                repo,
                run_dir,
                state,
                item,
                actor="aw-test",
                host="oc",
                terminal_states=frozenset(
                    {"executed", "failed", "fail-gate", "skipped"}
                ),
                success_states=frozenset({"executed"}),
                asker=fake_pass_asker,
            )
            self.assertEqual(disp.outcome, rs.ORCH_DISPATCH_RETIRE, disp.detail)
            self.assertEqual(item["status"], "executed")
            executed_parent = (
                repo / ".aw" / "records" / "plans" / "executed" / parent.name
            )
            self.assertTrue(executed_parent.is_file())
            self.assertFalse(parent.exists())

    def test_retired_child_still_named_by_id6_still_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            fx = _setup_split_scenario(
                repo,
                parent_status="to-review",
                rewrite_parent_row=False,
                include_id_col=True,
            )
            parent = fx["parent"]
            coverage_record.write(parent, "pass", model="fixture", tool="test")

            res = readiness.review_readiness(repo, parent, ask=False)
            self.assertFalse(res.ready)
            codes = [(f.code, f.subject) for f in res.findings]
            self.assertIn((readiness.CODE_CHILD_TERMINAL, "74tew-mob46"), codes)

    def test_order_only_table_with_only_retired_child_still_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            fx = _setup_split_scenario(
                repo,
                parent_status="to-review",
                rewrite_parent_row=False,
                include_id_col=False,
            )
            parent = fx["parent"]
            coverage_record.write(parent, "pass", model="fixture", tool="test")

            res = readiness.review_readiness(repo, parent, ask=False)
            self.assertFalse(res.ready)
            codes = [(f.code, f.subject) for f in res.findings]
            self.assertIn((readiness.CODE_CHILD_TERMINAL, "74tew-mob46"), codes)

    def test_declared_nonexistent_replacement_id6_flags_unauthored_not_masked_by_retired(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            fx = _setup_split_scenario(
                repo,
                parent_status="to-review",
                rewrite_parent_row=True,
                include_id_col=True,
            )
            parent = fx["parent"]
            parent.write_text(
                parent.read_text(encoding="utf-8").replace("29bum-zag71", "gho001"),
                encoding="utf-8",
            )
            coverage_record.write(parent, "pass", model="fixture", tool="test")

            res = readiness.review_readiness(repo, parent, ask=False)
            self.assertFalse(res.ready)
            codes = [f.code for f in res.findings]
            self.assertIn(readiness.CODE_CHILD_UNAUTHORED, codes)
            self.assertNotIn(readiness.CODE_CHILD_TERMINAL, codes)

    def test_declared_retired_replacement_id6_fails_closed_with_child_terminal_status(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            fx = _setup_split_scenario(
                repo,
                parent_status="to-review",
                rewrite_parent_row=True,
                include_id_col=True,
            )
            parent = fx["parent"]
            # Retire the replacement orchestrator itself to not-executed
            rc = status_set.run_set_command(
                ["not-executed", "29bum-zag71"],
                scoped_type="plans",
                repo_root=repo,
                args=argparse.Namespace(
                    message="retire replacement orchestrator",
                    actor="tester",
                    yes=True,
                    no_commit=True,
                    dry_run=False,
                    agent=False,
                    json=False,
                    quiet=True,
                    _verb_label="aw ipd set",
                ),
            )
            self.assertEqual(rc, 0)
            coverage_record.write(parent, "pass", model="fixture", tool="test")

            res = readiness.review_readiness(repo, parent, ask=False)
            self.assertFalse(res.ready)
            codes = [(f.code, f.subject) for f in res.findings]
            self.assertIn((readiness.CODE_CHILD_TERMINAL, "29bum-zag71"), codes)
            self.assertNotIn((readiness.CODE_CHILD_TERMINAL, "74tew-mob46"), codes)

    def test_absent_declared_id6_falls_back_to_active_same_order_child_in_retirement_and_readiness(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            fb_child = _create_plan(
                repo,
                id6="fbch01",
                setid="fbset",
                order=1,
                kind="child",
                status="draft",
                directory="pending",
                slug="fallback-active-child",
                body=_child_body(executed=False),
            )
            parent = _create_plan(
                repo,
                id6="par002",
                setid="fbset",
                order=0,
                kind="orchestrator",
                status="to-review",
                directory="pending",
                slug="fbset-orch",
                body=_orch_body([(1, "c0ch01", fb_child.name)], include_id_col=True),
            )
            coverage_record.write(parent, "pass", model="fixture", tool="test")
            _commit(repo, "chore: add fbset with placeholder id6 and draft child")

            unauthored, parsed = rs.find_unauthored_child_rows(
                parent.read_text(encoding="utf-8"),
                rs.read_set_membership(repo, "fbset"),
                repo=repo,
            )
            self.assertEqual((unauthored, parsed), ((), True))

            res_fb = readiness.review_readiness(repo, parent, ask=False)
            self.assertFalse(res_fb.ready)
            codes = [(f.code, f.subject) for f in res_fb.findings]
            self.assertNotIn(
                readiness.CODE_CHILD_UNAUTHORED, [f.code for f in res_fb.findings]
            )
            self.assertIn((readiness.CODE_CHILD_STATUS, "fbch01"), codes)

            # Sibling Set with placeholder c0ch01 and executed Order 01 child
            fb_child2 = _create_plan(
                repo,
                id6="fbch02",
                setid="fbset2",
                order=1,
                kind="child",
                status="executed",
                directory="executed",
                slug="fallback-executed-child",
                body=_child_body(executed=True),
            )
            parent2 = _create_plan(
                repo,
                id6="par003",
                setid="fbset2",
                order=0,
                kind="orchestrator",
                status="approved",
                directory="pending",
                slug="fbset2-orch",
                body=_orch_body([(1, "c0ch01", fb_child2.name)], include_id_col=True),
            )
            coverage_record.write(parent2, "pass", model="fixture", tool="test")
            _commit(repo, "chore: add fbset2 with placeholder id6 and executed child")

            ret2 = rs.evaluate_set_retirement(repo, "fbset2")
            self.assertTrue(ret2.eligible, f"refused: {ret2.detail}")
            self.assertEqual(ret2.reason, rs.RETIRE_ELIGIBLE)

            res_fb2 = readiness.review_readiness(repo, parent2, ask=False)
            self.assertTrue(res_fb2.ready, f"unexpected findings: {res_fb2.findings}")

    def test_absent_declared_id6_with_only_retired_same_order_child_refuses_retirement_and_dispatch(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            fx = _setup_split_scenario(
                repo,
                parent_status="approved",
                rewrite_parent_row=True,
                include_id_col=True,
            )
            parent = fx["parent"]
            parent.write_text(
                parent.read_text(encoding="utf-8").replace("29bum-zag71", "gho001"),
                encoding="utf-8",
            )
            coverage_record.write(parent, "pass", model="fixture", tool="test")
            _commit(repo, "chore: replace order 03 declared id6 with absent gho001")

            unauthored, parsed = rs.find_unauthored_child_rows(
                parent.read_text(encoding="utf-8"),
                rs.read_set_membership(repo, "clientpaths"),
                repo=repo,
            )
            self.assertEqual((unauthored, parsed), (("03",), True))

            ret = rs.evaluate_set_retirement(repo, "clientpaths")
            self.assertFalse(ret.eligible)
            self.assertEqual(ret.reason, rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS)
            self.assertEqual(ret.unauthored_rows, ("03",))

            run_dir = repo / ".aw" / "records" / "runs" / "run-test-unauth-retired"
            run_dir.mkdir(parents=True, exist_ok=True)
            item = {
                "position": 1,
                "id6": "par001",
                "setid": "clientpaths",
                "configured_file": parent.relative_to(repo).as_posix(),
                "artifact_type": "ipd",
                "kind": "orchestrator",
                "action": "orchestrate",
                "status": "queued",
                "attempts": [],
            }
            state = {
                "run_id": "run-test-unauth-retired",
                "repo": str(repo),
                "options": {"model": "test-model"},
                "queue": [item],
            }
            with mock.patch.object(ipd_lifecycle, "retire_orchestrator") as spy_retire:
                disp = rs.dispatch_orchestrator_item(
                    repo,
                    run_dir,
                    state,
                    item,
                    actor="aw-test",
                    host="oc",
                    terminal_states=frozenset(
                        {"executed", "failed", "fail-depend", "fail-gate", "skipped"}
                    ),
                    success_states=frozenset({"executed"}),
                )

            self.assertEqual(disp.outcome, rs.ORCH_DISPATCH_TERMINATE)
            self.assertEqual(disp.reason, rs.RETIRE_REFUSED_UNAUTHORED_CHILD_ROWS)
            spy_retire.assert_not_called()
            self.assertTrue(parent.is_file())
            self.assertEqual(parent.parent.name, "pending")


if __name__ == "__main__":
    unittest.main()

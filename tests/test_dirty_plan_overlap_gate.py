"""Behavioral tests for overlapping dirty tracked paths and HEAD status drift gates (IPD 39teh-xoj62).

Covers:
(a) Pure lane_containment.evaluate_clean_base and runner_shared.clean_base_launch_decision
    across clean, disjoint dirty, overlapping dirty (consented and unconsented), and shared-tree shapes.
(b) Overlap detection for own artifact path, companion metadata log (modified and working-tree-deleted),
    metadata-v2 list and legacy string Scope-Paths (literal, directory, glob, grandfathered skip),
    external companion IPDs with in-repo Scope-Paths, and carrier targets (reproducing the backlog
    51roq-tew40 three-plan carrier-overlap incident shape).
(c) Committed HEAD vs working-tree status mismatch detection across metadata-v2 IPDs, legacy IPDs,
    non-IPD records (spec, backlog, prompt), and uncommitted new artifacts, proving --allow-dirty-base
    cannot waive HEAD status drift.
(d) Run-start initialize_run across both oc and agy covering interactive [y/N] accept/decline/EOF,
    non-interactive refusal and --allow-dirty-base consent, disjoint dirty warning pass-through,
    non-actionable reviewed/skip item exclusion, and unborn-HEAD repo compatibility.
(e) Per-item execute_item_core dispatch enforcement across both oc and agy covering mid-run dirty
    overlap and mid-run HEAD status drift before worktree allocation across execute, review, plan,
    and prompt execution, plus disjoint CLEAN_BASE_WARN and shared-tree refusal preservation.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import lane_containment, render_stream, runner_shared
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests.record_builder import RecordBuilder
from tests.support import (
    clean_git_env,
    coordinator_role,
    git,
    init_repo,
    make_fake_executable,
)

_HOSTS = (
    ("oc", oc_runipd),
    ("agy", agy_runipd),
)


def _git_commit_all(repo: Path, message: str = "commit fixture") -> None:
    env = clean_git_env()
    git(repo, "add", "-A", env=env)
    git(repo, "commit", "-q", "-m", message, env=env)


def _make_v2_plan(
    repo: Path,
    *,
    id6: str,
    setid: str = "demo",
    order: int = 1,
    status: str = "approved",
    scope_paths: Any = "src/app.py",
    body: str | None = None,
    slug: str = "sample-plan",
) -> Path:
    if body is None:
        body = (
            "## Goal\n"
            "Test plan.\n\n"
            "## Detailed Implementation Checklist (TODO)\n"
            "- [ ] E-01 Perform change\n"
            "  - Depends on: none\n"
            "  - Expected outcome: Change performed.\n"
            "  - Execution state: pending\n\n"
            "## Project conventions discovered (Step 0)\n"
            "- Standard repository conventions.\n\n"
            "## Findings\n"
            "| ID | Finding | Evidence |\n"
            "| --- | --- | --- |\n"
            "| F-1 | Test finding | test evidence |\n\n"
            "## Proposed changes (ordered, validatable)\n"
            "1. Update target file.\n\n"
            "## Deferred / out of scope (with reason)\n"
            "- None.\n\n"
            "## Scope check\n"
            "- Over-scope: none.\n"
            "- Under-scope: none.\n\n"
            "## Required tests / validation\n"
            "- Run unit tests.\n\n"
            "## Spec / documentation sync\n"
            "- None.\n\n"
            "## Open questions\n"
            "- None.\n\n"
            "## Validation and cross-check (verify before reporting done)\n"
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: Pasted command output.\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n\n"
            "## Approval and execution gate\n"
            "- Size assessment: standard\n"
            "- Cohesion rationale: not required\n"
        )
    approval = (
        '2026-12-10, human ("approved"): Approved for test.'
        if status == "approved"
        else None
    )
    written = Path(
        RecordBuilder(repo).plan(
            title=f"Plan {id6}",
            when="2026-12-10",
            plan_role="child",
            scope_paths=scope_paths,
            item_dependencies="none",
            status=status,
            approval=approval,
            set=setid,
            order=order,
            slug=slug,
            highest_e_allocated="01",
            author="test",
            id6=id6,
            body=body,
        )
    )
    if status in ("reviewed", "approved"):
        meta_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
        lines = [
            ln
            for ln in meta_path.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        last_ev = json.loads(lines[-1])
        next_seq = int(last_ev["seq"]) + 1
        next_append = int(last_ev.get("append", next_seq)) + 1
        rev_ev = {
            "actor": {"tool": "aw meta log-review"},
            "append": next_append,
            "at": "2026-12-10T05:30:00+00:00",
            "findings_summary": "0 findings",
            "op": "review",
            "readiness": "go-pending-approval",
            "review_depth": "standard",
            "review_kind": "gate",
            "reviewer": "test-reviewer",
            "round": 1,
            "seq": next_seq,
            "v": 1,
            "verdict": "APPROVE",
        }
        lines.append(json.dumps(rev_ev, sort_keys=True))
        meta_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return written


def _make_legacy_plan(
    repo: Path,
    *,
    id6: str,
    setid: str = "legacy",
    order: int = 1,
    status: str = "approved",
    scope_paths: str = "src/app.py",
    slug: str = "legacy-plan",
) -> Path:
    plan_dir = repo / ".aw" / "records" / "plans" / "pending"
    plan_dir.mkdir(parents=True, exist_ok=True)
    plan_path = plan_dir / f"20261210-{setid}-{order:02d}-{id6}-{slug}.ipd.md"
    approval_line = (
        '- Approval: 2026-12-10, human ("approved"): Approved for test.\n'
        if status == "approved"
        else ""
    )
    plan_path.write_text(
        f"# IPD: Legacy Plan {id6}\n\n"
        f"- Id: {id6}\n"
        f"- Set: {setid}\n"
        f"- Order: {order:02d}\n"
        f"- Status: {status}\n"
        f"- Plan-Role: child\n"
        f"- Scope-Paths: {scope_paths}\n"
        f"- Item-Dependencies: none\n"
        f"- Highest-E-Allocated: 01\n"
        f"{approval_line}\n"
        "## Goal\nLegacy plan.\n\n"
        "## Detailed Implementation Checklist (TODO)\n"
        "- [ ] E-01 Do legacy work\n"
        "  - Depends on: none\n"
        "  - Expected outcome: Done.\n"
        "  - Execution state: pending\n\n"
        "## Validation and cross-check (verify before reporting done)\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: Pasted output.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n",
        encoding="utf-8",
    )
    return plan_path


def _transition_v2_status_in_wt(
    repo: Path,
    artifact_path: Path,
    id6: str,
    new_status: str,
    *,
    by_human: bool = False,
) -> None:
    """Append a status transition event to the v2 metadata log and update the front-matter mirror."""
    meta_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    lines = [
        ln for ln in meta_path.read_text(encoding="utf-8").splitlines() if ln.strip()
    ]
    parsed = [json.loads(ln) for ln in lines]
    last_ev = parsed[-1]
    next_seq = int(last_ev["seq"]) + 1
    next_append = int(last_ev.get("append", next_seq)) + 1
    prev_status = "draft"
    for item_ev in parsed:
        if item_ev.get("to"):
            prev_status = str(item_ev["to"])
        elif isinstance(item_ev.get("fields"), dict) and item_ev["fields"].get(
            "status"
        ):
            prev_status = str(item_ev["fields"]["status"])
    ev: dict[str, Any] = {
        "actor": {"tool": "test"},
        "append": next_append,
        "at": "2026-12-10T06:00:00+00:00",
        "from": prev_status,
        "message": f"transition to {new_status}",
        "op": "transition",
        "seq": next_seq,
        "to": new_status,
        "v": 1,
    }
    if by_human:
        ev["by_human"] = True
    lines.append(json.dumps(ev, sort_keys=True))
    if new_status == "approved" and by_human:
        ap_ev = {
            "actor": {"tool": "test"},
            "append": next_append,
            "at": "2026-12-10T06:00:00+00:00",
            "by_human": True,
            "fields": {
                "approval": '2026-12-10, human ("approved"): Approved in working tree.'
            },
            "op": "set",
            "seq": next_seq + 1,
            "v": 1,
        }
        lines.append(json.dumps(ap_ev, sort_keys=True))
    meta_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    text = artifact_path.read_text(encoding="utf-8")
    updated_lines = []
    in_fm = False
    replaced = False
    for idx, line in enumerate(text.splitlines()):
        if idx == 0 and line.strip() == "---":
            in_fm = True
            updated_lines.append(line)
            continue
        if in_fm and line.strip() == "---":
            in_fm = False
            updated_lines.append(line)
            continue
        if in_fm and not replaced and line.startswith("status:"):
            updated_lines.append(f"status: {new_status}")
            replaced = True
            continue
        updated_lines.append(line)
    artifact_path.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")


def _make_fake_agent(tmp_path: Path, name: str, marker_file: Path) -> Path:
    return make_fake_executable(
        tmp_path / name,
        "#!/usr/bin/env python3\n"
        "from pathlib import Path\n"
        f"with Path({str(marker_file)!r}).open('a', encoding='utf-8') as f:\n"
        "    f.write('invoked\\n')\n",
    )


def _read_events(run_dir: Path) -> list[dict[str, Any]]:
    ev_path = run_dir / "events.jsonl"
    if not ev_path.is_file():
        return []
    return [
        json.loads(line)
        for line in ev_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class PureCleanBaseAndDecisionTests(unittest.TestCase):
    """E-01 & E-02(c,d): Pure evaluate_clean_base, clean_base_launch_decision, and notices."""

    def test_clean_base_disjoint_vs_overlapping_and_shared_tree(self) -> None:
        porcelain_clean = ""
        for shared_tree in (False, True):
            res = lane_containment.evaluate_clean_base(
                porcelain_clean,
                shared_tree=shared_tree,
                overlapping_paths=("src/a.py",),
            )
            self.assertTrue(res.clean)
            self.assertEqual(res.dirty_paths, ())
            self.assertEqual(res.overlapping_paths, ())
            self.assertFalse(res.refuses)
            dec = runner_shared.clean_base_launch_decision(res)
            self.assertEqual(dec.verdict, runner_shared.CLEAN_BASE_PROCEED)
            self.assertEqual(dec.overlapping_paths, ())

        # Disjoint dirty tracked path: identical clean/dirty_paths on both paths,
        # isolated refuses=False (CLEAN_BASE_WARN even with allow_dirty_base=True),
        # shared_tree refuses=True.
        porcelain_disjoint = " M docs/notes.md\n"
        iso_disjoint = lane_containment.evaluate_clean_base(
            porcelain_disjoint,
            shared_tree=False,
            overlapping_paths=("src/app.py",),
        )
        shared_disjoint = lane_containment.evaluate_clean_base(
            porcelain_disjoint,
            shared_tree=True,
            overlapping_paths=("src/app.py",),
        )
        self.assertEqual(iso_disjoint.clean, shared_disjoint.clean)
        self.assertEqual(iso_disjoint.dirty_paths, shared_disjoint.dirty_paths)
        self.assertFalse(iso_disjoint.clean)
        self.assertEqual(iso_disjoint.dirty_paths, ("docs/notes.md",))
        self.assertEqual(iso_disjoint.overlapping_paths, ())
        self.assertFalse(iso_disjoint.refuses)
        self.assertTrue(shared_disjoint.refuses)

        dec_warn = runner_shared.clean_base_launch_decision(
            iso_disjoint, allow_dirty_base=True
        )
        self.assertEqual(dec_warn.verdict, runner_shared.CLEAN_BASE_WARN)
        self.assertEqual(dec_warn.overlapping_paths, ())

        dec_shared_refuse = runner_shared.clean_base_launch_decision(
            shared_disjoint, allow_dirty_base=False
        )
        self.assertEqual(dec_shared_refuse.verdict, runner_shared.CLEAN_BASE_REFUSE)
        dec_shared_consent = runner_shared.clean_base_launch_decision(
            shared_disjoint, allow_dirty_base=True
        )
        self.assertEqual(dec_shared_consent.verdict, runner_shared.CLEAN_BASE_CONSENTED)

        # Overlapping dirty tracked paths: normalized, sorted, deduplicated intersection;
        # clean and dirty_paths stay identical across shared_tree=False and shared_tree=True;
        # isolated refuses=True with fail-merge + stale-worktree reason.
        porcelain_overlap = " M src/app.py\n M docs/other.md\n M lib/util.py\n"
        iso_overlap = lane_containment.evaluate_clean_base(
            porcelain_overlap,
            shared_tree=False,
            overlapping_paths=(
                "./lib/util.py",
                "src\\app.py",
                "src/app.py",
                "absent.py",
            ),
        )
        shared_overlap = lane_containment.evaluate_clean_base(
            porcelain_overlap,
            shared_tree=True,
            overlapping_paths=(
                "./lib/util.py",
                "src\\app.py",
                "src/app.py",
                "absent.py",
            ),
        )
        self.assertEqual(iso_overlap.clean, shared_overlap.clean)
        self.assertEqual(iso_overlap.dirty_paths, shared_overlap.dirty_paths)
        self.assertEqual(iso_overlap.overlapping_paths, ("lib/util.py", "src/app.py"))
        self.assertTrue(iso_overlap.refuses)
        self.assertTrue(shared_overlap.refuses)
        self.assertIn("lib/util.py", iso_overlap.reason)
        self.assertIn("src/app.py", iso_overlap.reason)
        self.assertIn("fail-merge", iso_overlap.reason)
        self.assertIn("stale worktree", iso_overlap.reason)
        self.assertIn("do NOT touch their work", iso_overlap.reason)

        dec_refuse = runner_shared.clean_base_launch_decision(
            iso_overlap, allow_dirty_base=False
        )
        self.assertEqual(dec_refuse.verdict, runner_shared.CLEAN_BASE_REFUSE)
        self.assertEqual(dec_refuse.overlapping_paths, ("lib/util.py", "src/app.py"))

        dec_consented = runner_shared.clean_base_launch_decision(
            iso_overlap, allow_dirty_base=True
        )
        self.assertEqual(dec_consented.verdict, runner_shared.CLEAN_BASE_CONSENTED)
        self.assertEqual(dec_consented.overlapping_paths, ("lib/util.py", "src/app.py"))
        self.assertIn("lib/util.py", dec_consented.reason)
        self.assertIn("src/app.py", dec_consented.reason)

    def test_launch_decision_notices_and_flag_help(self) -> None:
        report = runner_shared.TrackedDirtReport(total=1, sample=("src/app.py",))
        self.assertIn("Disjoint dirty tracked paths warn", report.notice)
        self.assertIn("overlap", report.notice.lower())
        self.assertIn("REFUSE", report.notice)
        self.assertIn("--allow-dirty-base", report.notice)

        allow_flag = next(
            f for f in runner_shared.RUN_POLICY_FLAGS if f.flag == "--allow-dirty-base"
        )
        self.assertIn("disjoint dirty tracked paths warn", allow_flag.help.lower())
        self.assertIn("overlapping dirty tracked paths", allow_flag.help.lower())
        self.assertIn("head-vs-working-tree", allow_flag.help.lower())


class OverlapDetectionTests(unittest.TestCase):
    """E-02(a): Own artifact, metadata log (modified & deleted), Scope-Paths, external companion, carriers."""

    def setUp(self) -> None:
        super().setUp()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = init_repo(Path(self._tmp.name) / "repo")
        patcher = mock.patch.dict(os.environ, clean_git_env(), clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_overlap_own_plan_and_meta_log_modified_and_deleted(self) -> None:
        plan_path = _make_v2_plan(self.repo, id6="aa11bb", scope_paths=["src/app.py"])
        (self.repo / "src").mkdir(parents=True, exist_ok=True)
        (self.repo / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
        (self.repo / "unrelated.txt").write_text("ok\n", encoding="utf-8")
        _git_commit_all(self.repo, "add plan and src")

        item = {
            "id6": "aa11bb",
            "action": "execute",
            "status": "queued",
            "artifact_type": "ipd",
            "configured_file": plan_path.relative_to(self.repo).as_posix(),
        }
        # Disjoint dirty file only -> no overlap
        (self.repo / "unrelated.txt").write_text("dirty\n", encoding="utf-8")
        self.assertEqual(runner_shared.item_dirty_overlap_paths(self.repo, item), ())

        # Own plan file dirty -> own-plan overlap
        plan_path.write_text(
            plan_path.read_text(encoding="utf-8") + "\n<!-- note -->\n",
            encoding="utf-8",
        )
        plan_rel = plan_path.relative_to(self.repo).as_posix()
        rep = runner_shared.queue_dirty_overlap_report(self.repo, [item])
        self.assertEqual(rep.overlapping_paths, (plan_rel,))
        self.assertEqual(
            [(e.path, e.source) for e in rep.entries], [(plan_rel, "own-plan")]
        )

        # Restore plan file, modify companion metadata log -> meta-log overlap
        git(self.repo, "checkout", "--", plan_rel, env=clean_git_env())
        meta_rel = ".aw/records/meta/aa11bb.jsonl"
        meta_path = self.repo / meta_rel
        meta_path.write_text(
            meta_path.read_text(encoding="utf-8") + "\n", encoding="utf-8"
        )
        rep_mod = runner_shared.queue_dirty_overlap_report(self.repo, [item])
        self.assertEqual(rep_mod.overlapping_paths, (meta_rel,))
        self.assertEqual(
            [(e.path, e.source) for e in rep_mod.entries], [(meta_rel, "meta-log")]
        )

        # Delete tracked companion metadata log in working tree -> STILL matched!
        meta_path.unlink()
        rep_del = runner_shared.queue_dirty_overlap_report(self.repo, [item])
        self.assertEqual(rep_del.overlapping_paths, (meta_rel,))
        self.assertEqual(
            [(e.path, e.source) for e in rep_del.entries], [(meta_rel, "meta-log")]
        )

    def test_overlap_scope_paths_v2_list_legacy_string_and_grandfathered(self) -> None:
        for rel in (
            "src/app.py",
            "lib/sub/mod.py",
            "tests/test_one.py",
            "docs/guide.md",
        ):
            p = self.repo / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("base\n", encoding="utf-8")

        v2_plan = _make_v2_plan(
            self.repo,
            id6="bb22cc",
            scope_paths=["src/app.py", "lib/", "tests/*.py"],
        )
        legacy_plan = _make_legacy_plan(
            self.repo,
            id6="cc33dd",
            scope_paths="src/app.py, lib/, tests/**/*.py",
        )
        v2_gf = _make_v2_plan(
            self.repo,
            id6="dd44ee",
            scope_paths="grandfathered",
            slug="gf-v2",
        )
        legacy_gf = _make_legacy_plan(
            self.repo,
            id6="ee55ff",
            scope_paths="grandfathered",
            slug="gf-legacy",
        )
        _git_commit_all(self.repo, "add scope path fixtures")

        dirty = {"src/app.py", "lib/sub/mod.py", "tests/test_one.py", "docs/guide.md"}
        for id6, path in (("bb22cc", v2_plan), ("cc33dd", legacy_plan)):
            item = {
                "id6": id6,
                "action": "execute",
                "status": "queued",
                "artifact_type": "ipd",
                "configured_file": path.relative_to(self.repo).as_posix(),
            }
            ov = runner_shared.item_dirty_overlap_paths(
                self.repo, item, dirty_paths=dirty
            )
            self.assertEqual(ov, ("lib/sub/mod.py", "src/app.py", "tests/test_one.py"))

        for id6, path in (("dd44ee", v2_gf), ("ee55ff", legacy_gf)):
            item = {
                "id6": id6,
                "action": "execute",
                "status": "queued",
                "artifact_type": "ipd",
                "configured_file": path.relative_to(self.repo).as_posix(),
            }
            self.assertEqual(
                runner_shared.item_dirty_overlap_paths(
                    self.repo, item, dirty_paths=dirty
                ),
                (),
            )

    def test_overlap_external_companion_plan_checks_in_repo_scope_paths(self) -> None:
        (self.repo / "src").mkdir(parents=True, exist_ok=True)
        (self.repo / "src" / "target.py").write_text("v1\n", encoding="utf-8")
        _git_commit_all(self.repo, "commit target")

        ext_dir = Path(self._tmp.name) / "companion_records"
        ext_plan = _make_v2_plan(ext_dir, id6="ex11aa", scope_paths=["src/target.py"])
        (self.repo / "src" / "target.py").write_text("v2 dirty\n", encoding="utf-8")
        item = {
            "id6": "ex11aa",
            "action": "execute",
            "status": "queued",
            "artifact_type": "ipd",
            "configured_file": str(ext_plan),
        }
        ov = runner_shared.item_dirty_overlap_paths(self.repo, item)
        self.assertEqual(ov, ("src/target.py",))

    def test_overlap_carrier_target_backlog_51roq_three_plan_incident(self) -> None:
        """Reproduce backlog 51roq-tew40: 0cjiv5 & pqcx6o have uncommitted approvals, 77pdvl carries 0cjiv5."""
        body_0cjiv5 = (
            "## Goal\nDoc audit part 1.\n\n"
            "## Detailed Implementation Checklist (TODO)\n"
            "- [ ] E-01 Update docs\n"
            "  - Depends on: none\n"
            "  - Expected outcome: Updated.\n"
            "  - Execution state: pending\n\n"
            "## Deferred / out of scope (with reason)\n"
            "- Follow-up verification of cross-links.\n"
            "  - Carrier: 77pdvl\n\n"
            "## Validation and cross-check (verify before reporting done)\n"
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: Pasted output.\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n"
        )
        plan_a = _make_v2_plan(
            self.repo,
            id6="0cjiv5",
            setid="docaudit",
            order=1,
            status="reviewed",
            scope_paths=["docs/a.md"],
            body=body_0cjiv5,
            slug="doc-a",
        )
        plan_b = _make_v2_plan(
            self.repo,
            id6="pqcx6o",
            setid="docaudit",
            order=2,
            status="reviewed",
            scope_paths=["docs/b.md"],
            slug="doc-b",
        )
        plan_c = _make_v2_plan(
            self.repo,
            id6="77pdvl",
            setid="docaudit",
            order=3,
            status="approved",
            scope_paths=["docs/c.md"],
            slug="doc-c",
        )
        _git_commit_all(self.repo, "commit three plans before uncommitted approvals")

        # Uncommitted approvals on 0cjiv5 and pqcx6o (while 77pdvl is clean and committed approved)
        _transition_v2_status_in_wt(
            self.repo, plan_a, "0cjiv5", "approved", by_human=True
        )
        _transition_v2_status_in_wt(
            self.repo, plan_b, "pqcx6o", "approved", by_human=True
        )

        item_c = {
            "id6": "77pdvl",
            "action": "execute",
            "status": "queued",
            "artifact_type": "ipd",
            "configured_file": plan_c.relative_to(self.repo).as_posix(),
        }
        rep = runner_shared.queue_dirty_overlap_report(self.repo, [item_c])
        plan_a_rel = plan_a.relative_to(self.repo).as_posix()
        meta_a_rel = ".aw/records/meta/0cjiv5.jsonl"
        self.assertIn(plan_a_rel, rep.overlapping_paths)
        self.assertIn(meta_a_rel, rep.overlapping_paths)
        self.assertTrue(all(e.source == "carrier-target" for e in rep.entries))
        self.assertEqual(rep.affected_id6s, ("77pdvl",))


class HeadStatusMismatchTests(unittest.TestCase):
    """E-02(b): HEAD status comparison across v2 IPDs, legacy IPDs, spec/backlog/prompt, and new plans."""

    def setUp(self) -> None:
        super().setUp()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = init_repo(Path(self._tmp.name) / "repo")
        patcher = mock.patch.dict(os.environ, clean_git_env(), clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_head_status_mismatch_v2_legacy_non_ipd_and_uncommitted_new(self) -> None:
        # 1. Metadata-v2 IPD: HEAD reviewed -> WT approved
        v2_plan = _make_v2_plan(
            self.repo, id6="aa1001", status="reviewed", scope_paths=["src/a.py"]
        )
        # 2. Legacy IPD: HEAD reviewed -> WT approved
        legacy_plan = _make_legacy_plan(
            self.repo, id6="bb2002", status="reviewed", scope_paths="src/b.py"
        )
        # 3. Spec (v2): HEAD draft -> WT to-review
        spec_path = Path(
            RecordBuilder(self.repo).spec(
                title="Test Spec",
                id6="sp3003",
                status="draft",
                slug="test-spec",
            )
        )
        # 4. Backlog (v2): HEAD parked -> WT open
        backlog_path = Path(
            RecordBuilder(self.repo).backlog(
                summary="Test backlog",
                id6="bk4004",
                status="parked",
                slug="test-backlog",
            )
        )
        # 5. Prompt (v2): HEAD executed -> WT pending
        prompt_path = Path(
            RecordBuilder(self.repo).prompt(
                title="Test prompt",
                id6="pr5005",
                status="executed",
                slug="test-prompt",
            )
        )
        _git_commit_all(self.repo, "commit initial statuses")

        # Edit working-tree statuses without committing
        _transition_v2_status_in_wt(
            self.repo, v2_plan, "aa1001", "approved", by_human=True
        )
        legacy_plan.write_text(
            legacy_plan.read_text(encoding="utf-8").replace(
                "- Status: reviewed", "- Status: approved"
            ),
            encoding="utf-8",
        )
        _transition_v2_status_in_wt(self.repo, spec_path, "sp3003", "to-review")
        _transition_v2_status_in_wt(self.repo, backlog_path, "bk4004", "open")
        _transition_v2_status_in_wt(self.repo, prompt_path, "pr5005", "pending")

        # 6. Uncommitted new plan (absent at HEAD)
        new_plan = _make_v2_plan(
            self.repo,
            id6="nw6006",
            status="approved",
            scope_paths=["src/new.py"],
            slug="new-uncommitted",
        )

        # Direct read_head_artifact_status assertions
        self.assertEqual(
            runner_shared.read_head_artifact_status(
                self.repo, v2_plan, record_type="ipd", id6="aa1001"
            ),
            runner_shared.HeadArtifactStatus(exists=True, status="reviewed"),
        )
        self.assertEqual(
            runner_shared.read_head_artifact_status(
                self.repo, legacy_plan, record_type="ipd", id6="bb2002"
            ),
            runner_shared.HeadArtifactStatus(exists=True, status="reviewed"),
        )
        self.assertEqual(
            runner_shared.read_head_artifact_status(
                self.repo, spec_path, record_type="spec", id6="sp3003"
            ),
            runner_shared.HeadArtifactStatus(exists=True, status="draft"),
        )
        self.assertEqual(
            runner_shared.read_head_artifact_status(
                self.repo, backlog_path, record_type="backlog", id6="bk4004"
            ),
            runner_shared.HeadArtifactStatus(exists=True, status="parked"),
        )
        self.assertEqual(
            runner_shared.read_head_artifact_status(
                self.repo, prompt_path, record_type="prompt", id6="pr5005"
            ),
            runner_shared.HeadArtifactStatus(exists=True, status="executed"),
        )
        self.assertEqual(
            runner_shared.read_head_artifact_status(
                self.repo, new_plan, record_type="ipd", id6="nw6006"
            ),
            runner_shared.HeadArtifactStatus(exists=False, status=None),
        )

        queue = [
            {
                "id6": "aa1001",
                "action": "execute",
                "status": "queued",
                "artifact_type": "ipd",
                "configured_file": v2_plan.relative_to(self.repo).as_posix(),
            },
            {
                "id6": "bb2002",
                "action": "execute",
                "status": "queued",
                "artifact_type": "ipd",
                "configured_file": legacy_plan.relative_to(self.repo).as_posix(),
            },
            {
                "id6": "sp3003",
                "action": "review",
                "status": "queued",
                "artifact_type": "spec",
                "configured_file": spec_path.relative_to(self.repo).as_posix(),
            },
            {
                "id6": "bk4004",
                "action": "plan",
                "status": "queued",
                "artifact_type": "backlog",
                "configured_file": backlog_path.relative_to(self.repo).as_posix(),
            },
            {
                "id6": "pr5005",
                "action": "execute",
                "status": "queued",
                "artifact_type": "prompt",
                "configured_file": prompt_path.relative_to(self.repo).as_posix(),
            },
            {
                "id6": "nw6006",
                "action": "execute",
                "status": "queued",
                "artifact_type": "ipd",
                "configured_file": new_plan.relative_to(self.repo).as_posix(),
            },
        ]
        mismatches = runner_shared.find_head_status_mismatches(
            self.repo, queue, {"isolate_worktree": True}
        )
        by_id = {m.id6: m for m in mismatches}
        self.assertEqual(
            set(by_id.keys()),
            {"aa1001", "bb2002", "sp3003", "bk4004", "pr5005", "nw6006"},
        )
        self.assertEqual(
            (by_id["aa1001"].head_status, by_id["aa1001"].working_status),
            ("reviewed", "approved"),
        )
        self.assertEqual(
            (by_id["bb2002"].head_status, by_id["bb2002"].working_status),
            ("reviewed", "approved"),
        )
        self.assertEqual(
            (by_id["sp3003"].head_status, by_id["sp3003"].working_status),
            ("draft", "to-review"),
        )
        self.assertEqual(
            (by_id["bk4004"].head_status, by_id["bk4004"].working_status),
            ("parked", "open"),
        )
        self.assertEqual(
            (by_id["pr5005"].head_status, by_id["pr5005"].working_status),
            ("executed", "pending"),
        )
        self.assertTrue(by_id["nw6006"].absent_at_head)

        # Prove enforce_overlapping_dirty_base_gate refuses even when allow_dirty_base=True
        run_dir = self.repo / ".aw" / "records" / "runs" / "run-head-test"
        run_dir.mkdir(parents=True, exist_ok=True)
        state = {
            "repo": str(self.repo),
            "run_id": "run-head-test",
            "queue": queue,
            "options": {"isolate_worktree": True, "allow_dirty_base": True},
        }
        (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
        with self.assertRaises(runner_shared.DriverError) as ctx:
            runner_shared.enforce_overlapping_dirty_base_gate(
                run_dir,
                state,
                repo=self.repo,
                interactive=False,
                allow_dirty_base=True,
            )
        self.assertIn("aa1001", str(ctx.exception))
        self.assertIn("Commit", str(ctx.exception))
        events = _read_events(run_dir)
        self.assertTrue(
            any(e.get("event") == "head-status-mismatch-refused" for e in events)
        )
        disk_state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
        for item in disk_state["queue"]:
            refusal = render_stream.refusal_of_item(item)
            self.assertIsNotNone(refusal)
            self.assertEqual(refusal.code, "head-status-mismatch")


class RunStartPreflightInitializeTests(unittest.TestCase):
    """E-03: Run-start initialize_run preflight across both oc and agy."""

    _run_seq = 0

    def _next_run_id(self, prefix: str) -> str:
        RunStartPreflightInitializeTests._run_seq += 1
        return f"run-{prefix}-{RunStartPreflightInitializeTests._run_seq:04d}"

    def _run_init(
        self,
        module: Any,
        repo: Path,
        selectors: list[str],
        *,
        extra_flags: list[str] | None = None,
        unattended: bool = True,
    ) -> tuple[Path, str]:
        run_id = self._next_run_id(module.__name__.split(".")[-1])
        cmd = [
            "start",
            *selectors,
            "--repo",
            str(repo),
            "--prepare-only",
            "--run-id",
            run_id,
        ]
        if unattended:
            cmd.append("--unattended")
        if extra_flags:
            cmd.extend(extra_flags)
        args = module.build_parser().parse_args(cmd)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            run_dir = module.initialize_run(args)
        return Path(run_dir), buf.getvalue()

    def test_initialize_preflight_head_mismatch_refuses_even_with_flag_both_hosts(
        self,
    ) -> None:
        for host_name, mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = init_repo(Path(td) / "repo")
                    with mock.patch.dict(os.environ, clean_git_env(), clear=True):
                        plan_path = _make_v2_plan(
                            repo,
                            id6="hm1001",
                            setid="hset",
                            status="reviewed",
                            scope_paths=["src/app.py"],
                        )
                        (repo / "src").mkdir(parents=True, exist_ok=True)
                        (repo / "src" / "app.py").write_text("v1\n", encoding="utf-8")
                        _git_commit_all(repo, "commit reviewed plan")
                        _transition_v2_status_in_wt(
                            repo, plan_path, "hm1001", "approved", by_human=True
                        )

                        with self.assertRaises(runner_shared.DriverError) as ctx:
                            self._run_init(
                                mod,
                                repo,
                                ["hm1001"],
                                extra_flags=["--allow-dirty-base"],
                            )
                        self.assertIn("hm1001", str(ctx.exception))
                        self.assertIn("reviewed", str(ctx.exception))
                        self.assertIn("approved", str(ctx.exception))

                        runs_dir = runner_shared.state_root(repo)
                        run_dirs = [p for p in runs_dir.iterdir() if p.is_dir()]
                        self.assertEqual(len(run_dirs), 1)
                        events = _read_events(run_dirs[0])
                        self.assertTrue(
                            any(
                                e.get("event") == "head-status-mismatch-refused"
                                for e in events
                            )
                        )
                        disk_state = json.loads(
                            (run_dirs[0] / "state.json").read_text(encoding="utf-8")
                        )
                        ref = render_stream.refusal_of_item(disk_state["queue"][0])
                        self.assertIsNotNone(ref)
                        self.assertEqual(ref.code, "head-status-mismatch")

    def test_initialize_preflight_overlap_noninteractive_refuse_and_flag_consent_both_hosts(
        self,
    ) -> None:
        for host_name, mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = init_repo(Path(td) / "repo")
                    with mock.patch.dict(os.environ, clean_git_env(), clear=True):
                        _make_v2_plan(
                            repo,
                            id6="ov2002",
                            setid="oset",
                            status="approved",
                            scope_paths=["src/app.py"],
                        )
                        (repo / "src").mkdir(parents=True, exist_ok=True)
                        (repo / "src" / "app.py").write_text("v1\n", encoding="utf-8")
                        _git_commit_all(repo, "commit approved plan and target")
                        # Dirty the Scope-Paths target (HEAD status matches working tree)
                        (repo / "src" / "app.py").write_text(
                            "v2 dirty\n", encoding="utf-8"
                        )

                        # Without --allow-dirty-base: refuses
                        with self.assertRaises(runner_shared.DriverError) as ctx:
                            self._run_init(mod, repo, ["ov2002"])
                        self.assertIn("src/app.py", str(ctx.exception))
                        self.assertIn("ov2002", str(ctx.exception))
                        self.assertIn("--allow-dirty-base", str(ctx.exception))

                        # With --allow-dirty-base: proceeds and records override="flag"
                        run_dir, _out = self._run_init(
                            mod,
                            repo,
                            ["ov2002"],
                            extra_flags=["--allow-dirty-base"],
                        )
                        events = _read_events(run_dir)
                        gate_evs = [
                            e
                            for e in events
                            if e.get("event") == "overlapping-dirty-base-gate"
                        ]
                        self.assertEqual(len(gate_evs), 1)
                        self.assertTrue(gate_evs[0]["proceed"])
                        self.assertEqual(gate_evs[0]["override"], "flag")
                        self.assertEqual(
                            gate_evs[0]["overlapping_paths"], ["src/app.py"]
                        )
                        self.assertEqual(gate_evs[0]["affected_id6s"], ["ov2002"])

    def test_initialize_preflight_interactive_tty_accept_decline_and_eof_both_hosts(
        self,
    ) -> None:
        for host_name, mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = init_repo(Path(td) / "repo")
                    with mock.patch.dict(os.environ, clean_git_env(), clear=True):
                        _make_v2_plan(
                            repo,
                            id6="tt3003",
                            setid="tset",
                            status="approved",
                            scope_paths=["src/app.py"],
                        )
                        (repo / "src").mkdir(parents=True, exist_ok=True)
                        (repo / "src" / "app.py").write_text("v1\n", encoding="utf-8")
                        _git_commit_all(repo, "commit approved plan")
                        (repo / "src" / "app.py").write_text(
                            "v2 dirty\n", encoding="utf-8"
                        )

                        seen_prompts: list[str] = []

                        def _capture_prompt(answer: str | None):
                            def _fn(q: str, *, timeout: Any = None) -> str | None:
                                seen_prompts.append(q)
                                return answer

                            return _fn

                        # Decline on empty, 'n', and EOF (None)
                        for reply in ("", "n", None):
                            seen_prompts.clear()
                            with (
                                mock.patch.object(
                                    runner_shared,
                                    "is_interactive_run",
                                    return_value=True,
                                ),
                                mock.patch.object(
                                    runner_shared,
                                    "prompt_for_gate_phrase",
                                    side_effect=_capture_prompt(reply),
                                ),
                            ):
                                with self.assertRaises(runner_shared.DriverError):
                                    self._run_init(
                                        mod, repo, ["tt3003"], unattended=False
                                    )
                            self.assertEqual(len(seen_prompts), 1)
                            self.assertIn("src/app.py", seen_prompts[0])
                            self.assertIn("tt3003", seen_prompts[0])
                            self.assertIn("scope-path", seen_prompts[0])

                        # Accept on 'y': persists allow_dirty_base=True and records override="interactive"
                        seen_prompts.clear()
                        with (
                            mock.patch.object(
                                runner_shared, "is_interactive_run", return_value=True
                            ),
                            mock.patch.object(
                                runner_shared,
                                "prompt_for_gate_phrase",
                                side_effect=_capture_prompt("y"),
                            ),
                        ):
                            run_dir, _out = self._run_init(
                                mod, repo, ["tt3003"], unattended=False
                            )
                        disk_state = json.loads(
                            (run_dir / "state.json").read_text(encoding="utf-8")
                        )
                        self.assertTrue(disk_state["options"]["allow_dirty_base"])
                        events = _read_events(run_dir)
                        gate_evs = [
                            e
                            for e in events
                            if e.get("event") == "overlapping-dirty-base-gate"
                        ]
                        self.assertEqual(len(gate_evs), 1)
                        self.assertTrue(gate_evs[0]["proceed"])
                        self.assertEqual(gate_evs[0]["override"], "interactive")

    def test_initialize_preflight_disjoint_dirty_and_non_actionable_exclusion_both_hosts(
        self,
    ) -> None:
        for host_name, mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = init_repo(Path(td) / "repo")
                    with mock.patch.dict(os.environ, clean_git_env(), clear=True):
                        _make_v2_plan(
                            repo,
                            id6="dj4004",
                            setid="dset",
                            order=1,
                            status="approved",
                            scope_paths=["src/app.py"],
                        )
                        rev_plan = _make_v2_plan(
                            repo,
                            id6="rv4005",
                            setid="dset",
                            order=2,
                            status="reviewed",
                            scope_paths=["src/other.py"],
                            slug="frozen-reviewed",
                        )
                        (repo / "src").mkdir(parents=True, exist_ok=True)
                        (repo / "src" / "app.py").write_text(
                            "clean\n", encoding="utf-8"
                        )
                        (repo / "docs").mkdir(parents=True, exist_ok=True)
                        (repo / "docs" / "disjoint.md").write_text(
                            "v1\n", encoding="utf-8"
                        )
                        _git_commit_all(repo, "commit set")

                        # Dirty a completely disjoint file AND dirty the frozen reviewed plan
                        (repo / "docs" / "disjoint.md").write_text(
                            "dirty disjoint\n", encoding="utf-8"
                        )
                        rev_plan.write_text(
                            rev_plan.read_text(encoding="utf-8") + "\n<!-- note -->\n",
                            encoding="utf-8",
                        )

                        # Interactive or non-interactive: neither prompts nor refuses!
                        with mock.patch.object(
                            runner_shared,
                            "prompt_for_gate_phrase",
                            side_effect=AssertionError(
                                "must not prompt on disjoint dirt"
                            ),
                        ):
                            run_dir, _out = self._run_init(mod, repo, ["dset"])
                        self.assertTrue((run_dir / "state.json").is_file())

    def test_initialize_preflight_unborn_head_repo_compatibility_both_hosts(
        self,
    ) -> None:
        for host_name, mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = Path(td) / "unborn"
                    repo.mkdir(parents=True, exist_ok=True)
                    env = clean_git_env()
                    git(repo, "init", "-q", env=env)
                    with mock.patch.dict(os.environ, env, clear=True):
                        _make_v2_plan(
                            repo,
                            id6="ub5005",
                            setid="uset",
                            status="approved",
                            scope_paths=["src/app.py"],
                        )
                        run_dir, _out = self._run_init(mod, repo, ["ub5005"])
                        self.assertTrue((run_dir / "state.json").is_file())


class PerItemDispatchEnforcementTests(unittest.TestCase):
    """E-04: Per-item execute_item_core enforcement and host wrapper forwarding on oc and agy."""

    def _make_run_state(
        self,
        repo: Path,
        host_name: str,
        item: dict[str, Any],
        fake_agent: Path,
        *,
        isolate_worktree: bool = True,
        allow_dirty_base: bool = False,
    ) -> tuple[Path, dict[str, Any]]:
        run_id = f"run-dispatch-{host_name}-{item['id6']}"
        run_dir = runner_shared.state_root(repo) / run_id
        for sub in ("outcomes", "prompts", "sessions"):
            (run_dir / sub).mkdir(parents=True, exist_ok=True)
        state: dict[str, Any] = {
            "repo": str(repo),
            "run_id": run_id,
            "queue": [item],
            "options": {
                "no_verify": True,
                "validate": False,
                "self_finalize": True,
                "isolate_worktree": isolate_worktree,
                "isolate_execute": isolate_worktree,
                "isolate_review": isolate_worktree,
                "isolate_plan": isolate_worktree,
                "allow_dirty_base": allow_dirty_base,
                "output_mode": "quiet",
                "opencode" if host_name == "oc" else "agy": str(fake_agent),
            },
        }
        (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
        return run_dir, state

    def test_host_wrappers_forward_overlapping_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td) / "repo")
            with mock.patch.dict(os.environ, clean_git_env(), clear=True):
                (repo / "a.py").write_text("v1\n", encoding="utf-8")
                (repo / "b.py").write_text("v1\n", encoding="utf-8")
                _git_commit_all(repo, "commit a and b")
                (repo / "a.py").write_text("v2\n", encoding="utf-8")
                (repo / "b.py").write_text("v2\n", encoding="utf-8")

                for host_name, mod in _HOSTS:
                    with self.subTest(host=host_name):
                        disjoint = mod.evaluate_clean_base_for_launch(
                            repo, shared_tree=False, overlapping_paths=("c.py",)
                        )
                        self.assertFalse(disjoint.clean)
                        self.assertEqual(disjoint.dirty_paths, ("a.py", "b.py"))
                        self.assertEqual(disjoint.overlapping_paths, ())
                        self.assertFalse(disjoint.refuses)

                        overlap = mod.evaluate_clean_base_for_launch(
                            repo, shared_tree=False, overlapping_paths=("a.py",)
                        )
                        self.assertFalse(overlap.clean)
                        self.assertEqual(overlap.dirty_paths, ("a.py", "b.py"))
                        self.assertEqual(overlap.overlapping_paths, ("a.py",))
                        self.assertTrue(overlap.refuses)

    def test_execute_item_dispatch_mid_run_overlap_and_head_drift_all_actions_both_hosts(
        self,
    ) -> None:
        """Exercise execute IPD, review spec, plan backlog, and prompt execution on oc & agy."""
        for host_name, mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    tmp = Path(td)
                    repo = init_repo(tmp / "repo")
                    with mock.patch.dict(os.environ, clean_git_env(), clear=True):
                        (repo / "src").mkdir(parents=True, exist_ok=True)
                        (repo / "src" / "app.py").write_text("v1\n", encoding="utf-8")
                        plan_p = _make_v2_plan(
                            repo,
                            id6="ex1001",
                            status="approved",
                            scope_paths=["src/app.py"],
                        )
                        spec_p = Path(
                            RecordBuilder(repo).spec(
                                title="Spec",
                                id6="sp2002",
                                status="to-review",
                                slug="sp",
                            )
                        )
                        bkl_p = Path(
                            RecordBuilder(repo).backlog(
                                summary="Backlog",
                                id6="bk3003",
                                status="open",
                                slug="bk",
                            )
                        )
                        pr_p = Path(
                            RecordBuilder(repo).prompt(
                                title="Prompt",
                                id6="pr4004",
                                status="pending",
                                slug="pr",
                            )
                        )
                        _git_commit_all(repo, "commit all four artifacts")

                        marker = tmp / f"marker_{host_name}.txt"
                        fake = _make_fake_agent(tmp, f"fake_{host_name}", marker)

                        cases = [
                            (
                                "execute",
                                "ipd",
                                "ex1001",
                                plan_p,
                                repo / "src" / "app.py",
                                "src/app.py",
                                "reviewed",
                            ),
                            (
                                "review",
                                "spec",
                                "sp2002",
                                spec_p,
                                spec_p,
                                spec_p.relative_to(repo).as_posix(),
                                "draft",
                            ),
                            (
                                "plan",
                                "backlog",
                                "bk3003",
                                bkl_p,
                                bkl_p,
                                bkl_p.relative_to(repo).as_posix(),
                                "parked",
                            ),
                            (
                                "execute",
                                "prompt",
                                "pr4004",
                                pr_p,
                                pr_p,
                                pr_p.relative_to(repo).as_posix(),
                                "executed",
                            ),
                        ]

                        for (
                            action,
                            atype,
                            id6,
                            art_path,
                            dirty_target,
                            expected_ov,
                            drift_status,
                        ) in cases:
                            with self.subTest(
                                action=action, atype=atype, mode="overlap"
                            ):
                                # Dirty overlapping target (preserving HEAD status)
                                orig = dirty_target.read_text(encoding="utf-8")
                                dirty_target.write_text(
                                    orig + "\n<!-- mid-run edit -->\n", encoding="utf-8"
                                )
                                try:
                                    item: dict[str, Any] = {
                                        "id6": id6,
                                        "setid": "demo",
                                        "position": 1,
                                        "action": action,
                                        "artifact_type": atype,
                                        "status": "queued",
                                        "configured_file": art_path.relative_to(
                                            repo
                                        ).as_posix(),
                                        "attempts": [],
                                    }
                                    run_dir, state = self._make_run_state(
                                        repo, host_name, item, fake
                                    )
                                    buf = io.StringIO()
                                    with (
                                        coordinator_role(),
                                        contextlib.redirect_stdout(buf),
                                        contextlib.redirect_stderr(buf),
                                    ):
                                        mod.execute_item(
                                            run_dir, state, item, recovery=False
                                        )

                                    self.assertFalse(marker.exists())
                                    self.assertEqual(item["status"], "fail-gate")
                                    self.assertEqual(
                                        item["attempts"][0]["disposition"], "fail-gate"
                                    )
                                    self.assertIsNone(
                                        item["attempts"][0].get("worktree")
                                    )
                                    ref = render_stream.refusal_of_item(item)
                                    self.assertIsNotNone(ref)
                                    self.assertEqual(ref.code, "overlapping-dirty-base")
                                    events = _read_events(run_dir)
                                    ref_evs = [
                                        e
                                        for e in events
                                        if e.get("event") == "clean-base-refused"
                                    ]
                                    self.assertEqual(len(ref_evs), 1)
                                    self.assertIn(
                                        expected_ov, ref_evs[0]["overlapping_paths"]
                                    )
                                finally:
                                    dirty_target.write_text(orig, encoding="utf-8")

                            with self.subTest(
                                action=action, atype=atype, mode="head_drift"
                            ):
                                # Mid-run HEAD status drift (even with allow_dirty_base=True!)
                                meta_file = (
                                    repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
                                )
                                orig_meta = meta_file.read_text(encoding="utf-8")
                                orig_art = art_path.read_text(encoding="utf-8")
                                _transition_v2_status_in_wt(
                                    repo, art_path, id6, drift_status
                                )
                                try:
                                    item = {
                                        "id6": id6,
                                        "setid": "demo",
                                        "position": 1,
                                        "action": action,
                                        "artifact_type": atype,
                                        "status": "queued",
                                        "configured_file": art_path.relative_to(
                                            repo
                                        ).as_posix(),
                                        "attempts": [],
                                    }
                                    run_dir, state = self._make_run_state(
                                        repo,
                                        host_name,
                                        item,
                                        fake,
                                        allow_dirty_base=True,
                                    )
                                    buf = io.StringIO()
                                    with (
                                        coordinator_role(),
                                        contextlib.redirect_stdout(buf),
                                        contextlib.redirect_stderr(buf),
                                    ):
                                        mod.execute_item(
                                            run_dir, state, item, recovery=False
                                        )

                                    self.assertFalse(marker.exists())
                                    self.assertEqual(item["status"], "fail-gate")
                                    self.assertEqual(
                                        item["attempts"][0]["disposition"], "fail-gate"
                                    )
                                    self.assertIsNone(
                                        item["attempts"][0].get("worktree")
                                    )
                                    ref = render_stream.refusal_of_item(item)
                                    self.assertIsNotNone(ref)
                                    self.assertEqual(ref.code, "head-status-mismatch")
                                    events = _read_events(run_dir)
                                    self.assertTrue(
                                        any(
                                            e.get("event")
                                            == "head-status-mismatch-refused"
                                            for e in events
                                        )
                                    )
                                finally:
                                    meta_file.write_text(orig_meta, encoding="utf-8")
                                    art_path.write_text(orig_art, encoding="utf-8")

    def _assert_disjoint_warns_and_shared_tree_refuses(
        self, host_name: str, mod: Any
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            repo = init_repo(tmp / "repo")
            with mock.patch.dict(os.environ, clean_git_env(), clear=True):
                (repo / "src").mkdir(parents=True, exist_ok=True)
                (repo / "src" / "app.py").write_text("v1\n", encoding="utf-8")
                (repo / "README.md").write_text("v1\n", encoding="utf-8")
                plan_p = _make_v2_plan(
                    repo,
                    id6="ds9009",
                    status="approved",
                    scope_paths=["src/app.py"],
                )
                _git_commit_all(repo, "commit plan and readme")

                # Dirty a disjoint tracked file
                (repo / "README.md").write_text("dirty disjoint\n", encoding="utf-8")

                marker = tmp / f"marker_shared_{host_name}.txt"
                fake = _make_fake_agent(tmp, f"fake_shared_{host_name}", marker)

                # 1. Shared-tree (isolate_worktree=False) MUST still refuse on disjoint dirty path
                shared_item: dict[str, Any] = {
                    "id6": "ds9009",
                    "setid": "demo",
                    "position": 1,
                    "action": "execute",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "configured_file": plan_p.relative_to(repo).as_posix(),
                    "attempts": [],
                }
                run_dir, state = self._make_run_state(
                    repo, host_name, shared_item, fake, isolate_worktree=False
                )
                buf = io.StringIO()
                with (
                    coordinator_role(),
                    contextlib.redirect_stdout(buf),
                    contextlib.redirect_stderr(buf),
                ):
                    mod.execute_item(run_dir, state, shared_item, recovery=False)
                self.assertFalse(marker.exists())
                self.assertEqual(shared_item["status"], "fail-gate")
                events = _read_events(run_dir)
                self.assertTrue(
                    any(e.get("event") == "clean-base-refused" for e in events)
                )

                # 2. Isolated item with disjoint dirty path records clean-base-warning,
                #    allocates a real worktree, and launches the agent.
                marker_iso = tmp / f"marker_iso_{host_name}.txt"
                fake_iso = _make_fake_agent(tmp, f"fake_iso_{host_name}", marker_iso)
                iso_item: dict[str, Any] = {
                    "id6": "ds9009",
                    "setid": "demo",
                    "position": 1,
                    "action": "execute",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "configured_file": plan_p.relative_to(repo).as_posix(),
                    "attempts": [],
                }
                run_dir2, state2 = self._make_run_state(
                    repo, host_name, iso_item, fake_iso, isolate_worktree=True
                )
                with (
                    coordinator_role(),
                    contextlib.redirect_stdout(io.StringIO()),
                    contextlib.redirect_stderr(io.StringIO()),
                ):
                    mod.execute_item(run_dir2, state2, iso_item, recovery=False)
                self.assertTrue(marker_iso.exists())
                self.assertIsNotNone(iso_item["attempts"][0].get("worktree"))
                events2 = _read_events(run_dir2)
                warn_evs = [
                    e for e in events2 if e.get("event") == "clean-base-warning"
                ]
                self.assertEqual(len(warn_evs), 1)
                self.assertIn("README.md", warn_evs[0]["dirty_paths"])

                # 3. Isolated item with overlapping dirty path + allow_dirty_base=True
                #    records clean-base-consented with overlapping_paths and proceeds.
                (repo / "src" / "app.py").write_text("dirty ov\n", encoding="utf-8")
                marker_cons = tmp / f"marker_cons_{host_name}.txt"
                fake_cons = _make_fake_agent(tmp, f"fake_cons_{host_name}", marker_cons)
                cons_item: dict[str, Any] = {
                    "id6": "ds9009",
                    "setid": "demo",
                    "position": 1,
                    "action": "execute",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "configured_file": plan_p.relative_to(repo).as_posix(),
                    "attempts": [],
                }
                run_dir3, state3 = self._make_run_state(
                    repo,
                    host_name,
                    cons_item,
                    fake_cons,
                    isolate_worktree=True,
                    allow_dirty_base=True,
                )
                with (
                    coordinator_role(),
                    contextlib.redirect_stdout(io.StringIO()),
                    contextlib.redirect_stderr(io.StringIO()),
                ):
                    mod.execute_item(run_dir3, state3, cons_item, recovery=False)
                self.assertTrue(marker_cons.exists())
                self.assertIsNotNone(cons_item["attempts"][0].get("worktree"))
                events3 = _read_events(run_dir3)
                cons_evs = [
                    e for e in events3 if e.get("event") == "clean-base-consented"
                ]
                self.assertEqual(len(cons_evs), 1)
                self.assertEqual(cons_evs[0]["overlapping_paths"], ["src/app.py"])

    def test_execute_item_dispatch_disjoint_warns_and_shared_tree_refuses_oc(
        self,
    ) -> None:
        self._assert_disjoint_warns_and_shared_tree_refuses("oc", oc_runipd)

    def test_execute_item_dispatch_disjoint_warns_and_shared_tree_refuses_agy(
        self,
    ) -> None:
        self._assert_disjoint_warns_and_shared_tree_refuses("agy", agy_runipd)


if __name__ == "__main__":
    unittest.main()

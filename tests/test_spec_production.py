"""Tests for spec production dispatch, verifiers, lifecycle arm, and report-only behavior.

Covers artdispatch 85niz-xez46 (Order 05, Set artdispatch):
- E-08: Production-outcome cases for 5.5 and 5.5b on both hosts (oc and agy).
- E-09: Lifecycle arm (no suite check, no finalize against spec, no backlog close),
        review-style integration, quarantine on failure, and report-only (5.5a).
- E-10: Direct unit tests for production verifiers (spec_plan_count,
        spec_plan_conformance, spec_plan_gate_carry).
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows import (
    artifact_meta,
    cli,
    production_checks,
    render_stream,
    run_viewer,
    runner_shared,
)
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder, assert_field

_HOSTS = (("oc", oc_runipd), ("agy", agy_runipd))
_GIT_TRANSIENT_IGNORE = shutil.ignore_patterns(
    "maintenance.lock", "gc.pid", "auto-gc.pid"
)
_SPEC_PRODUCTION_BASE_TEMPLATE: Path | None = None


def _reset_spec_production_base_template() -> None:
    global _SPEC_PRODUCTION_BASE_TEMPLATE
    _SPEC_PRODUCTION_BASE_TEMPLATE = None


def _setup_inproc_production(case: unittest.TestCase) -> None:
    baseline_patcher = mock.patch.object(
        runner_shared,
        "start_suite_baseline",
        return_value=(
            None,
            runner_shared.suite_baseline_absent(
                "disabled in unit fixture", base_commit=""
            ),
        ),
    )
    baseline_patcher.start()
    case.addCleanup(baseline_patcher.stop)

    inproc_cm = support.inproc_pinned_cli()
    inproc_cm.__enter__()
    case.addCleanup(inproc_cm.__exit__, None, None, None)


def _get_spec_production_base_template() -> Path:
    """Build one per-worker committed base fixture repo on clone_template_git_repo."""
    global _SPEC_PRODUCTION_BASE_TEMPLATE
    if (
        _SPEC_PRODUCTION_BASE_TEMPLATE is not None
        and (_SPEC_PRODUCTION_BASE_TEMPLATE / ".git").is_dir()
    ):
        return _SPEC_PRODUCTION_BASE_TEMPLATE

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-spec-prod-tpl-"))
    support.register_process_tempdir(
        tmp_root, reset=_reset_spec_production_base_template
    )
    tpl = support.clone_template_git_repo(tmp_root / "repo", with_commit=False)
    (tpl / ".gitignore").write_text(
        ".aw/state/index.db*\n.aw/state/locks/\n", encoding="utf-8"
    )
    (tpl / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    c_env = support.clean_git_env()
    subprocess.run(
        ["git", "add", ".gitignore", "README.md"],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-qm", "initial commit"],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    _SPEC_PRODUCTION_BASE_TEMPLATE = tpl
    return tpl


def _make_test_repo(path: Path) -> Path:
    tpl = _get_spec_production_base_template()
    path.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        tpl,
        path,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=_GIT_TRANSIENT_IGNORE,
    )
    return path


def _write_spec(
    repo: Path,
    *,
    id6: str,
    status: str = "approved",
    title: str = "Test Spec",
    slug: str = "test-spec",
    gate: str | None = None,
    filename_date: str = "20260927",
    spec_date: str = "2026-09-27",
    requirements: list[str] | None = None,
    acceptance: list[str] | None = None,
) -> Path:
    bucket = "approved" if status == "approved" else status
    req_section = ""
    if requirements:
        req_lines = "\n".join(f"- {r}" for r in requirements)
        req_section = f"\n## 2. Requirements\n{req_lines}\n"
    ac_section = ""
    if acceptance:
        ac_lines = "\n".join(f"- {a}" for a in acceptance)
        ac_section = f"\n## 3. Acceptance Criteria\n{ac_lines}\n"

    body = f"## 1. Overview\nOverview of spec {id6}.\n{req_section}{ac_section}"
    extra: dict[str, str] = {}
    if gate:
        extra["blocks_release"] = gate
    if filename_date == spec_date.replace("-", ""):
        return RecordBuilder(repo).spec(
            id6=id6,
            status=status,
            title=title,
            slug=slug,
            when=spec_date,
            disposition=bucket,
            author="tester",
            history=[f"- {spec_date} {status} (tester): set status"],
            body=body,
            **extra,
        )
    specs_dir = repo / ".aw" / "records" / "specs" / bucket
    specs_dir.mkdir(parents=True, exist_ok=True)
    file_path = specs_dir / f"{filename_date}-{id6}-01-{id6}-{slug}.spec.md"
    content = RecordBuilder().spec(
        id6=id6,
        status=status,
        title=title,
        slug=slug,
        when=spec_date,
        author="tester",
        history=[f"- {spec_date} {status} (tester): set status"],
        body=body,
        text_only=True,
        **extra,
    )
    file_path.write_text(content, encoding="utf-8")
    return file_path


def _write_conforming_plan(
    repo: Path,
    *,
    id6: str,
    spec_id6: str | None = "spc001",
    setid: str = "demo",
    order: int = 1,
    status: str = "to-review",
    gate: str | None = None,
    scope_paths: str | list[str] = "README.md",
    dependencies: str = "none",
    bucket: str = "pending",
    filename_date: str = "20260927",
    e_items: list[str] | None = None,
    v_items: list[str] | None = None,
) -> Path:
    highest_e = f"{len(e_items):02d}" if e_items else "01"

    if e_items:
        e_body_lines = []
        for i, text in enumerate(e_items, 1):
            e_body_lines.append(
                f"- [ ] E-{i:02d} {text}\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending"
            )
        e_body = "\n\n".join(e_body_lines)
    else:
        e_body = """- [ ] E-01 Work item
  - Depends on: none
  - Expected outcome: done
  - Execution state: pending"""

    if v_items:
        v_body_lines = []
        for i, text in enumerate(v_items, 1):
            target_e = min(i, len(e_items)) if e_items else 1
            if "validates E-" in text:
                v_prefix = f"- [ ] V-{i:02d} {text}"
            else:
                v_prefix = f"- [ ] V-{i:02d} validates E-{target_e:02d} {text}"
            v_body_lines.append(
                f"{v_prefix}\n  - Required evidence: check\n  - Observed evidence:\n  - Result: pending"
            )
        v_body = "\n\n".join(v_body_lines)
    else:
        v_body = """- [ ] V-01 validates E-01
  - Required evidence: check.
  - Observed evidence:
  - Result: pending"""

    body = f"""## Goal
Test goal for plan {id6}.

## Detailed Implementation Checklist (TODO)
### Task group 1: work
{e_body}

## Project conventions discovered (Step 0)
None.

## Findings
None.

## Proposed changes (ordered, validatable)
1. E-01 do work.

## Deferred / out of scope (with reason)
None.

## Scope check
- None.

## Required tests / validation
- None.

## Spec / documentation sync
- None.

## Open questions
- None.

## Validation and cross-check (verify before reporting done)
{v_body}

## Approval and execution gate
- Size assessment: standard
- Cohesion rationale: not required"""

    when_iso = f"{filename_date[:4]}-{filename_date[4:6]}-{filename_date[6:8]}"
    extra: dict[str, str] = {"highest_e_allocated": highest_e}
    if spec_id6:
        extra["from_spec"] = spec_id6
    if gate:
        extra["blocks_release"] = gate
    return RecordBuilder(repo).plan(
        id6=id6,
        title=f"Test Plan {id6}",
        when=when_iso,
        set=setid,
        order=order,
        status=status,
        scope_paths=scope_paths,
        item_dependencies=dependencies,
        priority="medium",
        work_kind="feature",
        author="test",
        disposition=bucket,
        slug="test-plan",
        history=[f"- 2026-09-27 {status} (test): created."],
        body=body,
        **extra,
    )


def _patch_host_agent(module, agent_fn):
    if module is oc_runipd:
        return mock.patch.object(oc_runipd, "run_opencode", agent_fn)

    def _agy_wrapper(state, run_dir, item, prompt_path, attempt_no, *args, **kwargs):
        work_dir = kwargs.get("work_dir")
        root = Path(work_dir) if work_dir else Path(state.get("repo", "."))
        plan_path = runner_shared.queue_artifact_path(root, item)
        return agent_fn(
            state, run_dir, item, plan_path, prompt_path, attempt_no, **kwargs
        )

    return mock.patch.object(agy_runipd, "run_agy_turn", _agy_wrapper)


class TestSpecProductionUnitE10(unittest.TestCase):
    """Direct unit tests for production verifiers against hand-built trees (E-10)."""

    def test_spec_plan_count(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write_spec(repo, id6="spc001", status="approved")

            # 1. 0 new plans -> fails SPEC-PLAN-COUNT
            findings = production_checks.spec_plan_count(repo, "spc001", set())
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0][0], "SPEC-PLAN-COUNT")
            self.assertIn("produced 0 new linked IPDs", findings[0][2])

            # 2. 1 conforming new plan -> passes
            _write_conforming_plan(repo, id6="pln001", spec_id6="spc001")
            findings = production_checks.spec_plan_count(repo, "spc001", set())
            self.assertEqual(findings, [])

            # 3. Baseline pln001 plus new pnew01 in same Set -> passes under amended rule
            _write_conforming_plan(repo, id6="pnew01", spec_id6="spc001")
            findings_same_set = production_checks.spec_plan_count(
                repo, "spc001", {"pln001"}
            )
            self.assertEqual(findings_same_set, [])

    def test_spec_plan_conformance(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write_spec(repo, id6="spc001", status="approved")

            # Conforming plan
            p_ok = _write_conforming_plan(repo, id6="pok001", spec_id6="spc001")
            self.assertEqual(
                production_checks.spec_plan_conformance(repo, "spc001", [p_ok]), []
            )

            # Draft status -> fails
            p_draft = _write_conforming_plan(
                repo, id6="pdr001", spec_id6="spc001", status="draft"
            )
            f_draft = production_checks.spec_plan_conformance(repo, "spc001", [p_draft])
            self.assertTrue(
                any(
                    code == "SPEC-PLAN-CONFORMANCE" and "plan-status" in msg
                    for code, _, msg in f_draft
                ),
                f_draft,
            )

            # TODO Scope-Paths -> fails
            p_todo = _write_conforming_plan(
                repo, id6="ptd001", spec_id6="spc001", scope_paths="TODO"
            )
            f_todo = production_checks.spec_plan_conformance(repo, "spc001", [p_todo])
            self.assertTrue(
                any(
                    code == "SPEC-PLAN-CONFORMANCE" and "scope-paths" in msg
                    for code, _, msg in f_todo
                ),
                f_todo,
            )

            # Missing From-Spec -> fails
            p_nofrom = _write_conforming_plan(repo, id6="pnf001", spec_id6=None)
            f_nofrom = production_checks.spec_plan_conformance(
                repo, "spc001", [p_nofrom]
            )
            self.assertTrue(
                any(
                    code == "SPEC-PLAN-CONFORMANCE" and "from-spec" in msg
                    for code, _, msg in f_nofrom
                ),
                f_nofrom,
            )

            # Unresolved Item-Dependencies -> fails
            p_unres = _write_conforming_plan(
                repo, id6="pun001", spec_id6="spc001", dependencies="unresolved"
            )
            f_unres = production_checks.spec_plan_conformance(repo, "spc001", [p_unres])
            self.assertTrue(
                any(
                    code == "SPEC-PLAN-CONFORMANCE" and "item-dependencies" in msg
                    for code, _, msg in f_unres
                ),
                f_unres,
            )

    def test_spec_plan_conformance_scope_paths_todo_handling(self):
        legitimate_cases: list[str | list[str]] = [
            "TODO.md",
            "docs/TODO.md",
            ".github/workflows/ci.yml, TODO.md",
            [".github/workflows/ci.yml", "TODO.md"],
        ]
        rejected_cases: list[str] = [
            "TODO",
            "TODO (fill in)",
            "TODO: pending",
            "README.md, TODO",
            "README.md, TODO: pending",
        ]

        for idx, scope_paths in enumerate(legitimate_cases, start=1):
            with self.subTest(kind="accepted", scope_paths=scope_paths):
                with tempfile.TemporaryDirectory() as td:
                    repo = Path(td)
                    _write_spec(repo, id6="spc001", status="approved")
                    plan = _write_conforming_plan(
                        repo,
                        id6=f"sa{idx:04d}",
                        spec_id6="spc001",
                        scope_paths=scope_paths,
                    )
                    self.assertEqual(
                        production_checks.spec_plan_conformance(repo, "spc001", [plan]),
                        [],
                    )

        for idx, scope_paths in enumerate(rejected_cases, start=1):
            with self.subTest(kind="rejected", scope_paths=scope_paths):
                with tempfile.TemporaryDirectory() as td:
                    repo = Path(td)
                    _write_spec(repo, id6="spc001", status="approved")
                    plan = _write_conforming_plan(
                        repo,
                        id6=f"sr{idx:04d}",
                        spec_id6="spc001",
                        scope_paths=scope_paths,
                    )
                    findings = production_checks.spec_plan_conformance(
                        repo, "spc001", [plan]
                    )
                    self.assertTrue(
                        any(
                            code == "SPEC-PLAN-CONFORMANCE"
                            and "check.scope-paths" in msg
                            and "Scope-Paths must be concrete" in msg
                            for code, _, msg in findings
                        ),
                        f"Expected SPEC-PLAN-CONFORMANCE check.scope-paths finding for {scope_paths!r}, got {findings!r}",
                    )

    def test_spec_plan_gate_carry(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            # Gated spec
            _write_spec(repo, id6="spcgat", status="approved", gate="next")
            # Ungated spec
            _write_spec(repo, id6="spcung", status="approved", gate=None)

            # Gated spec with matching plan -> passes
            p_g_match = _write_conforming_plan(
                repo, id6="pgmat1", spec_id6="spcgat", gate="next"
            )
            self.assertEqual(
                production_checks.spec_plan_gate_carry(repo, "spcgat", [p_g_match]), []
            )

            # Gated spec with omitted plan gate -> fails
            p_g_omit = _write_conforming_plan(
                repo, id6="pgomi1", spec_id6="spcgat", gate=None
            )
            f_omit = production_checks.spec_plan_gate_carry(repo, "spcgat", [p_g_omit])
            self.assertEqual(len(f_omit), 1)
            self.assertEqual(f_omit[0][0], "SPEC-PLAN-GATE-CARRY")
            self.assertIn("disagree on Blocks-Release", f_omit[0][2])

            # Ungated spec with omitted plan gate -> passes
            p_u_match = _write_conforming_plan(
                repo, id6="pumat1", spec_id6="spcung", gate=None
            )
            self.assertEqual(
                production_checks.spec_plan_gate_carry(repo, "spcung", [p_u_match]), []
            )

            # Ungated spec with invented plan gate -> fails
            p_u_inv = _write_conforming_plan(
                repo, id6="puinv1", spec_id6="spcung", gate="next"
            )
            f_inv = production_checks.spec_plan_gate_carry(repo, "spcung", [p_u_inv])
            self.assertEqual(len(f_inv), 1)
            self.assertEqual(f_inv[0][0], "SPEC-PLAN-GATE-CARRY")
            self.assertIn("disagree on Blocks-Release", f_inv[0][2])

    def test_commit_spec_transition_output_staged_rename_unstaged_move_and_note(
        self,
    ) -> None:
        # Case 1: Staged git mv rename (RM <old> -> <new>) and Case 3: In-place stage note
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            spec_path = _write_spec(repo, id6="spc010", status="approved")
            _write_conforming_plan(repo, id6="pln010", spec_id6="spc010")
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "add spec and plan"], cwd=repo, check=True
            )

            rel_spec = str(spec_path.relative_to(repo))
            rc = cli.main(
                [
                    "specs",
                    "set",
                    rel_spec,
                    "--status",
                    "implementing",
                    "--message",
                    "produced: pln010",
                    "--no-commit",
                    "--dir",
                    str(repo),
                ]
            )
            self.assertEqual(rc, 0)

            st_proc = subprocess.run(
                ["git", "status", "--porcelain", "--untracked-files=all"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            )
            rm_lines = [
                line
                for line in st_proc.stdout.splitlines()
                if line.startswith("RM ")
                and "specs/approved/" in line
                and "specs/implementing/" in line
            ]
            self.assertEqual(len(rm_lines), 1, st_proc.stdout)

            sha, rel_paths = runner_shared.commit_spec_transition_output(
                repo, "spc010", spec_path, run_id="run-unit-1", host_label="aw oc run"
            )
            self.assertTrue(sha)
            self.assertEqual(len(rel_paths), 3, rel_paths)
            old_rel = next(p for p in rel_paths if "specs/approved/" in p)
            new_rel = next(p for p in rel_paths if "specs/implementing/" in p)
            self.assertIn("specs/approved/", old_rel)
            self.assertIn("specs/implementing/", new_rel)
            self.assertIn(".aw/records/meta/spc010.jsonl", rel_paths)

            show_proc = subprocess.run(
                ["git", "show", "--name-status", "-M", "--format=%B", "HEAD"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            )
            show_out = show_proc.stdout
            self.assertIn("transition(spec): move spc010 -> implementing", show_out)
            self.assertIn("AW-Run: run-unit-1", show_out)
            self.assertIn("AW-Item: spc010", show_out)
            self.assertIn("AW-Committed-By: driver", show_out)
            r_lines = [
                line
                for line in show_out.splitlines()
                if line.startswith("R")
                and "specs/approved/" in line
                and "specs/implementing/" in line
            ]
            self.assertEqual(len(r_lines), 1, show_out)

            st_after = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            )
            non_untracked = [
                line
                for line in st_after.stdout.splitlines()
                if not line.startswith("?? ")
            ]
            self.assertEqual(non_untracked, [])

            # Case 3: In-place stage note (is_note=True)
            new_spec_path = repo / new_rel
            rc_note = cli.main(
                [
                    "specs",
                    "note",
                    str(new_spec_path),
                    "--message",
                    "stage planned by run run-unit-3: pln012",
                ]
            )
            self.assertEqual(rc_note, 0)

            sha_note, rel_paths_note = runner_shared.commit_spec_transition_output(
                repo,
                "spc010",
                new_spec_path,
                run_id="run-unit-3",
                is_note=True,
                host_label="aw oc run",
            )
            self.assertTrue(sha_note)
            self.assertEqual(rel_paths_note, (".aw/records/meta/spc010.jsonl",))

            show_note = subprocess.run(
                ["git", "show", "--name-status", "--format=%s", "HEAD"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            )
            note_lines = show_note.stdout.strip().splitlines()
            self.assertEqual(
                note_lines[0], "note(spec): record planned stage for spc010"
            )
            mod_lines = [line for line in note_lines[1:] if line.strip()]
            self.assertEqual(len(mod_lines), 1)
            self.assertEqual(mod_lines[0].split()[-1], ".aw/records/meta/spc010.jsonl")

        # Case 2: Unstaged move ( D <old> + ?? <new>)
        # (2a) Successful unstaged move commit
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            spec_path = _write_spec(repo, id6="spc011", status="approved")
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "add spec"], cwd=repo, check=True)

            content = spec_path.read_text(encoding="utf-8")
            spec_path.unlink()
            dest_path = (
                repo / ".aw" / "records" / "specs" / "implementing" / spec_path.name
            )
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_text(content, encoding="utf-8")

            old_rel = spec_path.relative_to(repo).as_posix()
            new_rel = dest_path.relative_to(repo).as_posix()

            st_unstaged = subprocess.run(
                ["git", "status", "--porcelain", "--untracked-files=all"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn(f" D {old_rel}", st_unstaged.stdout)
            self.assertIn(f"?? {new_rel}", st_unstaged.stdout)

            sha_2a, rel_paths_2a = runner_shared.commit_spec_transition_output(
                repo,
                "spc011",
                dest_path,
                run_id="run-unit-2",
                host_label="aw agy run",
            )
            self.assertTrue(sha_2a)
            self.assertEqual(rel_paths_2a, (old_rel, new_rel))

            show_2a = subprocess.run(
                ["git", "show", "--name-status", "-M", "--format=%s", "HEAD"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            )
            lines_2a = show_2a.stdout.strip().splitlines()
            self.assertEqual(
                lines_2a[0], "transition(spec): move spc011 -> implementing"
            )
            r_lines_2a = [
                ln
                for ln in lines_2a[1:]
                if ln.startswith("R") and old_rel in ln and new_rel in ln
            ]
            self.assertEqual(len(r_lines_2a), 1, show_2a.stdout)

        # (2b) Unstaged move with rejecting pre-commit hook
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            spec_path = _write_spec(repo, id6="spc011", status="approved")
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "add spec"], cwd=repo, check=True)

            content = spec_path.read_text(encoding="utf-8")
            spec_path.unlink()
            dest_path = (
                repo / ".aw" / "records" / "specs" / "implementing" / spec_path.name
            )
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_text(content, encoding="utf-8")

            old_rel = spec_path.relative_to(repo).as_posix()
            new_rel = dest_path.relative_to(repo).as_posix()

            hook_path = repo / ".git" / "hooks" / "pre-commit"
            hook_path.parent.mkdir(parents=True, exist_ok=True)
            hook_path.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
            hook_path.chmod(0o755)

            sha_2b, rel_paths_2b = runner_shared.commit_spec_transition_output(
                repo,
                "spc011",
                dest_path,
                run_id="run-unit-2",
                host_label="aw agy run",
            )
            self.assertIsNone(sha_2b)
            self.assertEqual(rel_paths_2b, (old_rel, new_rel))

            st_2b = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            )
            st_2b_lines = [ln.strip() for ln in st_2b.stdout.splitlines() if ln.strip()]
            self.assertEqual(
                st_2b_lines,
                [f"R  {old_rel} -> {new_rel}"],
                st_2b.stdout,
            )
            self.assertFalse(
                any(ln.startswith(" D ") or ln.startswith("D ") for ln in st_2b_lines)
            )


class TestSpecProductionE08(unittest.TestCase):
    """Production outcome cases for 5.5 and 5.5b on both hosts (E-08)."""

    def setUp(self) -> None:
        _setup_inproc_production(self)

    def test_5_5_success(self):
        """Case (1): fake agent writes one conformant to-review plan carrying From-Spec;
        item ends executed, spec moves to implementing via setter with history, not implemented.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(repo, id6="spc101", status="approved")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add spec"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-succ"
                    cmd = [
                        "start",
                        "spc101",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(target, id6="pln101", spec_id6="spc101")
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]

                    # Assert item executed
                    self.assertEqual(item["status"], "executed")
                    self.assertEqual(item["attempts"][0]["disposition"], "executed")

                    # Assert spec moved to implementing, not implemented
                    spec_files = list(
                        repo.glob(".aw/records/specs/**/20260927-spc101*.spec.md")
                    )
                    self.assertEqual(len(spec_files), 1)
                    spec_p = spec_files[0]
                    self.assertIn("/implementing/", str(spec_p).replace("\\", "/"))
                    assert_field(spec_p, "status", "implementing")
                    events = artifact_meta.history(
                        "spc101", project_context=artifact_meta.legacy_context(repo)
                    )
                    self.assertTrue(
                        any(
                            "produced by run run-" in str(ev.get("message") or "")
                            for ev in events
                        ),
                        f"Expected 'produced by run run-' in spc101 history events: {events}",
                    )

                    # Assert generated_next_actions recorded
                    gen_acts = item.get("generated_next_actions") or []
                    self.assertEqual(len(gen_acts), 1)
                    self.assertEqual(gen_acts[0]["id6"], "pln101")
                    self.assertEqual(gen_acts[0]["from_spec"], "spc101")

                    # Assert spec transition commit
                    spec_commit = item["attempts"][0].get("spec_transition_commit")
                    self.assertTrue(spec_commit)
                    events = [
                        json.loads(line)
                        for line in (run_dir / "events.jsonl")
                        .read_text(encoding="utf-8")
                        .splitlines()
                        if line.strip()
                    ]
                    self.assertTrue(
                        any(
                            e.get("event") == "spec-transition-committed"
                            and e.get("commit") == spec_commit
                            for e in events
                        )
                    )
                    show_out = subprocess.run(
                        [
                            "git",
                            "show",
                            "--name-status",
                            "-M",
                            "--format=%s",
                            spec_commit,
                        ],
                        cwd=repo,
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout
                    show_lines = show_out.strip().splitlines()
                    self.assertEqual(
                        show_lines[0], "transition(spec): move spc101 -> implementing"
                    )
                    rename_lines = [
                        ln
                        for ln in show_lines[1:]
                        if ln.startswith("R")
                        and "specs/approved/" in ln
                        and "specs/implementing/" in ln
                    ]
                    self.assertEqual(len(rename_lines), 1, show_out)
                    status_out = subprocess.run(
                        ["git", "status", "--porcelain"],
                        cwd=repo,
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout
                    self.assertFalse(
                        any(
                            "spc101" in ln and not ln.startswith("??")
                            for ln in status_out.splitlines()
                        ),
                        status_out,
                    )

    def test_5_5_refusal_count_zero(self):
        """Case (2): fake agent writes nothing -> ends fail-gate with SPEC-PLAN-COUNT,
        spec remains approved.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(repo, id6="spc102", status="approved")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add spec"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-cnt0"
                    cmd = [
                        "start",
                        "spc102",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        # writes nothing
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "SPEC-PLAN-COUNT")

                    # Spec remains approved
                    spec_files = list(
                        repo.glob(".aw/records/specs/**/20260927-spc102*.spec.md")
                    )
                    self.assertEqual(len(spec_files), 1)
                    assert_field(spec_files[0], "status", "approved")

    def test_5_5_refusal_count_missing_from_spec(self):
        """Case (3): fake agent writes plan lacking From-Spec -> ends fail-gate with SPEC-PLAN-COUNT,
        spec remains approved.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(repo, id6="spc103", status="approved")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add spec"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-nofrom"
                    cmd = [
                        "start",
                        "spc103",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(target, id6="pln103", spec_id6=None)
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "SPEC-PLAN-COUNT")

                    spec_files = list(
                        repo.glob(".aw/records/specs/**/20260927-spc103*.spec.md")
                    )
                    assert_field(spec_files[0], "status", "approved")

    def test_5_5_refusal_conformance_draft(self):
        """Case (4): fake agent writes plan with - Status: draft -> ends fail-gate with
        SPEC-PLAN-CONFORMANCE, spec remains approved.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(repo, id6="spc104", status="approved")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add spec"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-draft"
                    cmd = [
                        "start",
                        "spc104",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target, id6="pln104", spec_id6="spc104", status="draft"
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "SPEC-PLAN-CONFORMANCE")

                    spec_files = list(
                        repo.glob(".aw/records/specs/**/20260927-spc104*.spec.md")
                    )
                    assert_field(spec_files[0], "status", "approved")

    def test_duplicate_clause_live_plan_in_baseline(self):
        """Case (5): live plan with same From-Spec already exists in baseline -> fails SPEC-PLAN-COUNT,
        spec remains approved.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(repo, id6="spc105", status="approved")
                    # Existing live plan in pending/
                    _write_conforming_plan(repo, id6="pold01", spec_id6="spc105")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add spec and old plan"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-dup"
                    cmd = [
                        "start",
                        "spc105",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target, id6="pnew01", spec_id6="spc105", setid="second"
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "SPEC-PLAN-COUNT")
                    self.assertIn("reconcile duplicates", refusal.get("reason", ""))

                    spec_files = list(
                        repo.glob(".aw/records/specs/**/20260927-spc105*.spec.md")
                    )
                    assert_field(spec_files[0], "status", "approved")

    def test_5_5b_gate_carry_both_directions(self):
        """Case (6): 5.5b both directions of SPEC-PLAN-GATE-CARRY:
        - Gated spec: plan carrying gate passes, plan omitting gate fails.
        - Ungated spec: plan omitting gate passes, plan inventing gate fails.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    RecordBuilder(repo).release(
                        version="1.0.0",
                        id6="rel001",
                        status="planned",
                        when="2026-09-01",
                        slug="v1",
                    )
                    _write_spec(repo, id6="spcg01", status="approved", gate="next")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add gated spec"], cwd=repo, check=True
                    )

                    # Gated spec with omitted gate -> fail-gate
                    run_id = f"run-{host_label}-g-omit"
                    cmd = [
                        "start",
                        "spcg01",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent_omit(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target, id6="pgom01", spec_id6="spcg01", gate=None
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    base_head = subprocess.check_output(
                        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
                    ).strip()
                    with _patch_host_agent(mod, fake_agent_omit):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "SPEC-PLAN-GATE-CARRY")

                    # Reset committed produced plan file and any trailing turn-record commit.
                    subprocess.run(
                        ["git", "reset", "--hard", base_head], cwd=repo, check=True
                    )

                    # Gated spec with matching gate -> executed
                    run_id2 = f"run-{host_label}-g-match"
                    cmd2 = [
                        "start",
                        "spcg01",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id2,
                        "--no-isolate-worktree",
                    ]
                    args2 = mod.build_parser().parse_args(cmd2)
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir2 = mod.initialize_run(args2)

                    def fake_agent_match(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target, id6="pgma01", spec_id6="spcg01", gate="next"
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent_match):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir2, retry_incomplete=False)

                    state2 = json.loads(
                        (run_dir2 / "state.json").read_text(encoding="utf-8")
                    )
                    self.assertEqual(state2["queue"][0]["status"], "executed")

    def test_5_5_trace_success(self):
        """Case: post-cutover spec with requirements and ACs; agent produces plan citing all -> executed."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(
                        repo,
                        id6="spctr1",
                        status="approved",
                        filename_date="20261001",
                        spec_date="2026-10-01",
                        requirements=[
                            "R-1 First requirement.",
                            "R-2 Second requirement.",
                        ],
                        acceptance=["AC-1 First acceptance criterion."],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add post-cutover spec"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-tr-succ"
                    cmd = [
                        "start",
                        "spctr1",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target,
                            id6="plntr1",
                            spec_id6="spctr1",
                            filename_date="20261001",
                            e_items=[
                                "Implements `spctr1` R-1",
                                "Implements `spctr1` R-2",
                            ],
                            v_items=["Validates `spctr1` AC-1", "Validates check"],
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "executed")
                    self.assertEqual(item["attempts"][0]["disposition"], "executed")

    def test_5_5_trace_refusal_missing_requirement(self):
        """Case: post-cutover spec; plan omits R-2 -> fail-gate with SPEC-PLAN-TRACE, lane preserved."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(
                        repo,
                        id6="spctr2",
                        status="approved",
                        filename_date="20261001",
                        spec_date="2026-10-01",
                        requirements=[
                            "R-1 First requirement.",
                            "R-2 Second requirement.",
                        ],
                        acceptance=["AC-1 First acceptance criterion."],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add post-cutover spec"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-tr-fail"
                    cmd = [
                        "start",
                        "spctr2",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target,
                            id6="plntr2",
                            spec_id6="spctr2",
                            filename_date="20261001",
                            e_items=["Implements `spctr2` R-1 only"],
                            v_items=["Validates `spctr2` AC-1"],
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "SPEC-PLAN-TRACE")
                    self.assertIn("R-2", refusal.get("reason", ""))
                    self.assertIn("SPEC-PLAN-TRACE", refusal.get("reason", ""))

    def test_5_5_trace_grandfathered_pass(self):
        """Case: pre-cutover spec predating cutover; plan omits requirements -> passes."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(
                        repo,
                        id6="spcgf1",
                        status="approved",
                        filename_date="20260920",
                        spec_date="2026-09-20",
                        requirements=["R-1 First requirement."],
                        acceptance=["AC-1 First acceptance criterion."],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add pre-cutover spec"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-gf-pass"
                    cmd = [
                        "start",
                        "spcgf1",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target,
                            id6="plngf1",
                            spec_id6="spcgf1",
                            filename_date="20260920",
                            e_items=["Unrelated work"],
                            v_items=["Unrelated check"],
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "executed")

    def test_5_5_trace_unknown_reference(self):
        """Case: plan cites an unknown spec requirement -> fail-gate with SPEC-PLAN-TRACE."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(
                        repo,
                        id6="spcunk",
                        status="approved",
                        filename_date="20261001",
                        spec_date="2026-10-01",
                        requirements=["R-1 First requirement."],
                        acceptance=["AC-1 First acceptance criterion."],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add spec"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-tr-unk"
                    cmd = [
                        "start",
                        "spcunk",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target,
                            id6="plnunk",
                            spec_id6="spcunk",
                            filename_date="20261001",
                            e_items=["Implements `spcunk` R-1 and `spcunk` R-999"],
                            v_items=["Validates `spcunk` AC-1"],
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "SPEC-PLAN-TRACE")
                    self.assertIn("R-999", refusal.get("reason", ""))


class TestSpecProductionLifecycleArmAndReportE09(unittest.TestCase):
    """Lifecycle arm, side-effect isolation, quarantine, and report-only cases (E-09)."""

    def setUp(self) -> None:
        _setup_inproc_production(self)

    def test_no_execute_path_side_effects(self):
        """A production turn runs NO suite check, makes NO aw ipd finalize call against spec,
        and makes NO backlog close. Assert by patching collaborators to fail if called.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(repo, id6="spc201", status="approved")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add spec"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-arm"
                    cmd = [
                        "start",
                        "spc201",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(target, id6="pln201", spec_id6="spc201")
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    def fail_suite_check(*args, **kwargs):
                        raise AssertionError(
                            "run_suite_check must NOT be called for production turn!"
                        )

                    def fail_finalize(*args, **kwargs):
                        raise AssertionError(
                            "driver_finalize / aw ipd finalize must NOT be called against spec!"
                        )

                    def fail_backlog_close(*args, **kwargs):
                        raise AssertionError(
                            "process_backlog_close must NOT be called for production turn!"
                        )

                    with (
                        _patch_host_agent(mod, fake_agent),
                        mock.patch.object(
                            runner_shared, "run_suite_check", fail_suite_check
                        ),
                        mock.patch.object(
                            mod, "run_suite_check", fail_suite_check, create=True
                        ),
                        mock.patch.object(
                            runner_shared, "driver_finalize", fail_finalize
                        ),
                        mock.patch.object(
                            mod, "driver_finalize", fail_finalize, create=True
                        ),
                        mock.patch.object(
                            runner_shared, "process_backlog_close", fail_backlog_close
                        ),
                        mock.patch.object(
                            mod,
                            "process_backlog_close",
                            fail_backlog_close,
                            create=True,
                        ),
                    ):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    self.assertEqual(state["queue"][0]["status"], "executed")

    def test_review_style_integration_asserted(self):
        """Production turn takes review-style integration without suite revalidation."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(repo, id6="spc202", status="approved")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add spec"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-integ"
                    cmd = [
                        "start",
                        "spc202",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(target, id6="pln202", spec_id6="spc202")
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "executed")
                    self.assertTrue(item.get("prod_integrated"))
                    self.assertTrue(item["attempts"][0].get("prod_integrated"))
                    self.assertTrue(item["attempts"][0].get("spec_transition_commit"))
                    self.assertNotIn("preserved_worktree", item)
                    appr_files = list(
                        repo.glob(
                            ".aw/records/specs/approved/**/20260927-spc202*.spec.md"
                        )
                    )
                    self.assertEqual(appr_files, [])
                    impl_files = list(
                        repo.glob(
                            ".aw/records/specs/implementing/**/20260927-spc202*.spec.md"
                        )
                    )
                    self.assertEqual(len(impl_files), 1)
                    assert_field(impl_files[0], "status", "implementing")

    def test_quarantine_lane_preserved_on_failure(self):
        """A failed production leaves its isolated lane recorded as preserved in state (F-10)."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(repo, id6="spc203", status="approved")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add spec"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-quar"
                    cmd = [
                        "start",
                        "spc203",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        # writes nothing -> verification fails
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    self.assertIn("preserved_worktree", item)
                    self.assertEqual(item.get("preserved_lane_id"), "spc203")
                    self.assertTrue(Path(item["preserved_worktree"]).is_dir())

    def test_report_only_and_resume_spawns_nothing(self):
        """Report-only (5.5a): queue IDs before == after; generated_next_actions rendered
        in execution-report.md and run summary; run_viewer parses report table;
        resume spawns nothing.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(repo, id6="spc204", status="approved")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add spec"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-rep"
                    cmd = [
                        "start",
                        "spc204",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    state_before = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    queue_ids_before = [it["id6"] for it in state_before["queue"]]

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(target, id6="pln204", spec_id6="spc204")
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state_after = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    queue_ids_after = [it["id6"] for it in state_after["queue"]]

                    # 1. Queue IDs before equals after (produced plans not added to queue)
                    self.assertEqual(queue_ids_before, queue_ids_after)

                    # 2. generated_next_actions on item
                    gen_acts = (
                        state_after["queue"][0].get("generated_next_actions") or []
                    )
                    self.assertEqual(len(gen_acts), 1)
                    self.assertEqual(gen_acts[0]["id6"], "pln204")

                    # 3. execution-report.md has Generated next actions block
                    rep_path = run_dir / "execution-report.md"
                    self.assertTrue(rep_path.is_file())
                    rep_text = rep_path.read_text(encoding="utf-8")
                    self.assertIn("## Generated next actions", rep_text)
                    self.assertIn("They were NOT run in this run", rep_text)
                    self.assertIn("pln204", rep_text)

                    # 4. render_run_summary_table contains summary block
                    summary_text = render_stream.render_run_summary_table(
                        state_after,
                        driver_label=host_label,
                    )
                    self.assertIn(
                        "Generated next actions (not run in this run):", summary_text
                    )
                    self.assertIn("pln204", summary_text)

                    # 5. run_viewer.load_run_summary parses the report successfully
                    parsed = run_viewer.load_run_summary(run_dir)
                    self.assertEqual(len(parsed.steps), 1)
                    self.assertEqual(parsed.steps[0].id6, "spc204")
                    self.assertEqual(parsed.steps[0].status, "executed")

                    # 6. Resume on completed run spawns no new turn
                    def fail_on_spawn(*args, **kwargs):
                        raise AssertionError(
                            "Spawn must NOT be called on resume of completed production run!"
                        )

                    with _patch_host_agent(mod, fail_on_spawn):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            res_rc = mod.main(
                                ["resume", str(run_dir), "--repo", str(repo)]
                            )
                        self.assertEqual(res_rc, 0)


class TestActionPlanEnforcementE07(unittest.TestCase):
    """Enforcement of --action plan and action-derived refusals (E-07)."""

    def setUp(self) -> None:
        _setup_inproc_production(self)

    def test_action_plan_legal_for_approved_spec(self):
        """--action plan is legal for an approved spec."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(repo, id6="spc301", status="approved")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add spec"], cwd=repo, check=True
                    )

                    cmd = [
                        "start",
                        "spc301",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--prepare-only",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)
                    self.assertTrue(Path(run_dir).is_dir())

    def test_action_plan_illegal_for_plan(self):
        """--action plan is illegal for a plan, message names plan and gives plan recovery."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_conforming_plan(repo, id6="pln301", status="to-review")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add plan"], cwd=repo, check=True
                    )

                    cmd = [
                        "start",
                        "pln301",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--prepare-only",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with self.assertRaises(runner_shared.DriverError) as cm:
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.initialize_run(args)

                    msg = str(cm.exception)
                    self.assertIn("--action plan is illegal", msg)
                    self.assertIn("pln301", msg)
                    self.assertIn("--action plan <selector>", msg)
                    self.assertNotIn("Review is the next legal action", msg)


class TestSpecProductionDeferredAndTracePrompt(unittest.TestCase):
    """Behavioral tests for qualified citation prompt and spec-plan-trace-deferred event (72wad-nit19 R-5, R-6, R-7 / AC-9)."""

    def setUp(self) -> None:
        _setup_inproc_production(self)

    def test_approved_spec_production_prompt_qualified_citation(self):
        """build_spec_production_prompt for approved post-cutover spec includes item 8 with qualified citation instruction and uncited IDs."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            spec_path = _write_spec(
                repo,
                id6="spcdef",
                status="approved",
                filename_date="20261001",
                spec_date="2026-10-01",
                requirements=[
                    "R-1 Mandatory requirement one.",
                    "R-2 [Should] Should requirement two.",
                    "R-3 [Deferred] Deferred requirement three.",
                ],
                acceptance=[
                    "AC-1 Mandatory acceptance one.",
                    "AC-2 [Deferred] Deferred acceptance two.",
                    "AC-3 [Should] Should acceptance three.",
                ],
            )
            item = {"id6": "spcdef", "initial_status": "approved"}
            prompt = runner_shared.build_spec_production_prompt(
                item, {}, repo / "run", spec_path, repo
            )
            self.assertIn("## Production Contract", prompt)
            self.assertIn(
                "8. Mandatory uncited requirement and acceptance items awaiting coverage:",
                prompt,
            )
            self.assertIn("AC-1", prompt)
            self.assertIn("R-1", prompt)
            self.assertIn("per spec 72wad-nit19 6.2b.", prompt)
            self.assertIn("spcdef R-2", prompt)

    def test_spec_production_with_deferred_ids_emits_partial_pass_event_both_hosts(
        self,
    ):
        """Spec production on an approved post-cutover spec with [Deferred] IDs on BOTH hosts
        emits spec-plan-trace-deferred event in events.jsonl with partial=True and deferred_ids."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(
                        repo,
                        id6="spcdef",
                        status="approved",
                        filename_date="20261001",
                        spec_date="2026-10-01",
                        requirements=[
                            "R-1 Mandatory requirement one.",
                            "R-2 [Should] Should requirement two.",
                            "R-3 [Deferred] Deferred requirement three.",
                        ],
                        acceptance=[
                            "AC-1 Mandatory acceptance one.",
                            "AC-2 [Deferred] Deferred acceptance two.",
                            "AC-3 [Should] Should acceptance three.",
                        ],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add fixture spec"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-deferred"
                    cmd = [
                        "start",
                        "spcdef",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target,
                            id6="plndef",
                            spec_id6="spcdef",
                            filename_date="20261001",
                            e_items=["Implements `spcdef` R-1 and `spcdef` R-3"],
                            v_items=["Validates `spcdef` AC-1 and `spcdef` AC-3"],
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "executed")

                    events = [
                        json.loads(line)
                        for line in (run_dir / "events.jsonl")
                        .read_text(encoding="utf-8")
                        .splitlines()
                        if line.strip()
                    ]
                    deferred_events = [
                        e
                        for e in events
                        if e.get("event") == "spec-plan-trace-deferred"
                    ]
                    self.assertEqual(len(deferred_events), 1)
                    dev = deferred_events[0]
                    self.assertEqual(dev["id6"], "spcdef")
                    self.assertTrue(dev["partial"])
                    self.assertEqual(dev["deferred_ids"], ["AC-2", "R-3"])

    def test_spec_production_without_deferred_ids_emits_no_deferred_event(self):
        """A passing production on a spec declaring no [Deferred] IDs writes zero spec-plan-trace-deferred records."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_spec(
                        repo,
                        id6="spcnod",
                        status="approved",
                        filename_date="20261001",
                        spec_date="2026-10-01",
                        requirements=["R-1 Mandatory requirement one."],
                        acceptance=["AC-1 Mandatory acceptance one."],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add fixture spec"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-nodef"
                    cmd = [
                        "start",
                        "spcnod",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target,
                            id6="plnnod",
                            spec_id6="spcnod",
                            filename_date="20261001",
                            e_items=["Implements `spcnod` R-1"],
                            v_items=["Validates `spcnod` AC-1"],
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    events = [
                        json.loads(line)
                        for line in (run_dir / "events.jsonl")
                        .read_text(encoding="utf-8")
                        .splitlines()
                        if line.strip()
                    ]
                    deferred_events = [
                        e
                        for e in events
                        if e.get("event") == "spec-plan-trace-deferred"
                    ]
                    self.assertEqual(len(deferred_events), 0)

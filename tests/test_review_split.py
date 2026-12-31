"""Behavioral unit and scripted-host tests for automated post-review plan splitting.

Covers spec 34var-nim29 Section 10, Section 12, AC-11, and AC-12 (Set revsteps2, IPD 34daj-tek48):
- Split eligibility refusal matrix (approved pre-review / post-demotion initial_status, split_from).
- R6 split recommendation detection matrix.
- Split Set validation matrix (setid length/uniqueness, orchestrator + child shape, to-review status,
  author lint, durable carrier, orchestrator readiness/coverage).
- Transactional graph transfer via artifact_meta set/unset events, string & structured
  item_dependencies rewriting, _carrier_is_executed backlog closure, and RETIRED header.
- Complete rollback on authoring, validation, prerequisite, graph-transfer, and retirement failures.
- Scripted-host runner split hook across both OpenCode (`oc`) and Antigravity (`agy`) hosts,
  classify_review_writes allowlisting of split paths, next_actions emission, and queue freeze.
"""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    artifact_audit,
    artifact_meta,
    check_engine,
    coverage_record,
    review_split,
    runner_shared,
    split_coverage,
)
from tests.record_builder import RecordBuilder


def _covered_evidence(
    orig_path: Path,
    orig_id6: str,
    *,
    host: str = "oc",
    mapping: tuple[tuple[str, str, str, str], ...] = (
        ("E-01", "covered", "nchl01", "E-01"),
    ),
) -> split_coverage.SplitCoverageEvidence:
    return split_coverage.SplitCoverageEvidence(
        answer="covered",
        original_id6=orig_id6,
        original_digest=split_coverage.original_digest(
            orig_path.read_text(encoding="utf-8")
        ),
        host=host,
        detail="SPLIT: PRESERVES ORIGINAL",
        quotes=(),
        mapping=mapping,
    )


def _init_git_repo(repo_root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=str(repo_root), check=True)
    subprocess.run(
        ["git", "config", "user.email", "tester@example.com"],
        cwd=str(repo_root),
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Tester"], cwd=str(repo_root), check=True
    )


def _git_commit_all(repo_root: Path, message: str) -> None:
    subprocess.run(["git", "add", "."], cwd=str(repo_root), check=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", message], cwd=str(repo_root), check=True
    )


def _conforming_child_body(
    *,
    deferred: str = "- None.",
    todo_placeholder: bool = False,
    missing_v: bool = False,
) -> str:
    action_text = (
        "TODO implement the feature later"
        if todo_placeholder
        else "Implement the module helper in `agent_workflows/demo.py`."
    )
    v_section = (
        "## Validation and cross-check (verify before reporting done)\n\n- None.\n"
        if missing_v
        else (
            "## Validation and cross-check (verify before reporting done)\n\n"
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: paste `python3 -m pytest tests/test_demo.py` pass output.\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n"
        )
    )
    return "\n".join(
        [
            "## Goal",
            "",
            "Implement one focused slice cleanly.",
            "",
            "## Detailed Implementation Checklist (TODO)",
            "",
            f"- [ ] E-01 {action_text}",
            "  - Depends on: none",
            "  - Expected outcome: `agent_workflows/demo.py` implements the behavior.",
            "  - Execution state: pending",
            "",
            "## Project conventions discovered (Step 0)",
            "",
            "- Behavioral tests execute real code and assert observable outcomes.",
            "",
            "## Findings",
            "",
            "| Area | Current state | Required change |",
            "|---|---|---|",
            "| Demo helper | Missing helper | Add helper in `agent_workflows/demo.py` |",
            "",
            "## Proposed changes (ordered, validatable)",
            "",
            "1. Add helper function in `agent_workflows/demo.py` and tests in `tests/test_demo.py`.",
            "",
            "## Deferred / out of scope (with reason)",
            "",
            deferred,
            "",
            "## Scope check",
            "",
            "- Over-scope: none.",
            "- Under-scope: none.",
            "",
            "## Required tests / validation",
            "",
            "1. Run `python3 -m pytest tests/test_demo.py`.",
            "",
            "## Spec / documentation sync",
            "",
            "- No documentation changes required.",
            "",
            "## Open questions",
            "",
            "- None.",
            "",
            v_section,
            "## Approval and execution gate",
            "",
            "- Size assessment: standard",
            "- Cohesion rationale: not required",
            "",
            "Execute only after explicit human approval.",
        ]
    )


def _conforming_orch_body(
    child_rows: list[tuple[int, str, str]],
    *,
    split_coverage_rows: list[tuple[str, str, str, str]] | None = None,
) -> str:
    e_lines: list[str] = []
    v_lines: list[str] = []
    table_lines: list[str] = [
        "| Order | Id | File | What it does | Depends on |",
        "|---|---|---|---|---|",
    ]
    for idx, (order, cid, fname) in enumerate(child_rows, start=1):
        e_lines.extend(
            [
                f"- [ ] E-{idx:02d} CONFIRM {cid} REACHED executed",
                "  - Depends on: none",
                f"  - Expected outcome: `aw find plans {cid}` shows it under `.aw/records/plans/executed/`.",
                "  - Execution state: pending",
                "",
            ]
        )
        v_lines.extend(
            [
                f"- [ ] V-{idx:02d} validates E-{idx:02d}",
                f"  - Required evidence: paste `aw find plans {cid}` output showing it under `.aw/records/plans/executed/`.",
                "  - Observed evidence:",
                "  - Result: pending",
                "",
            ]
        )
        table_lines.append(
            f"| {order:02d} | `{cid}` | `{fname}` | Implements child slice {order:02d} | none |"
        )
    split_cov_section: list[str] = []
    if split_coverage_rows is not None:
        split_cov_section.extend(
            [
                "## Split coverage",
                "",
                "| Original | Disposition | Carrier | Replacement item |",
                "|---|---|---|---|",
            ]
        )
        for orig_k, disp, carrier, repl in split_coverage_rows:
            split_cov_section.append(
                f"| `{orig_k}` | `{disp}` | `{carrier}` | `{repl}` |"
            )
        split_cov_section.append("")
    return "\n".join(
        [
            "## Goal",
            "",
            "Coordinate child plans for the split Set and confirm all reach executed.",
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
            "- Every child plan listed above reaches `executed`.",
            "",
            "## Cross-IPD validation",
            "",
            "- Each child executes its targeted tests and bare `python3 -m pytest`.",
            "",
            *split_cov_section,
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
            "- Each child runs its own tests.",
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
            "- Size assessment: standard",
            "- Cohesion rationale: not required",
            "",
            "Execute only after explicit human approval.",
        ]
    )


def _create_plan_record(
    repo_root: Path,
    *,
    id6: str,
    set_id: str,
    order: int,
    slug: str,
    status: str = "to-review",
    plan_role: str = "child",
    body: str | None = None,
    from_backlog: str | None = None,
    from_spec: str | None = None,
    blocks_release: str | None = None,
    item_dependencies: Any = "none",
    scope_paths: list[str] | None = None,
    readiness: str | None = None,
    split_from: str | None = None,
    record_coverage: str | None = None,
    disposition: str = "pending",
) -> Path:
    fname = f"20261208-{set_id}-{order:02d}-{id6}-{slug}.ipd.md"
    rel_dest = f"plans/{disposition}/{fname}"
    fields: dict[str, Any] = {
        "status": status,
        "plan_role": plan_role,
        "title": f"Plan {id6} ({slug})",
        "author": "tester",
        "set": set_id,
        "order": order,
        "scope_paths": scope_paths
        if scope_paths is not None
        else (
            [f".aw/records/plans/{disposition}/{fname}"]
            if plan_role == "orchestrator"
            else ["agent_workflows/demo.py", "tests/test_demo.py"]
        ),
        "item_dependencies": item_dependencies,
        "dependency_declaration": (
            "none"
            if item_dependencies in (None, "none", [])
            else ("unresolved" if item_dependencies == "unresolved" else "listed")
        ),
        "priority": "medium",
        "work_kind": "feature",
        "highest_e_allocated": "01",
    }
    if from_backlog:
        fields["from_backlog"] = from_backlog
    if from_spec:
        fields["from_spec"] = from_spec
    if blocks_release:
        fields["blocks_release"] = blocks_release
    if split_from:
        fields["split_from"] = split_from

    events: list[dict[str, Any]] = []
    if readiness:
        events.append(
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "REJECT - NEEDS REPLAN"
                if readiness == "no-go"
                else "APPROVE",
                "readiness": readiness,
                "review_depth": "complex",
                "observed_day": "2026-12-08",
                "reviewer": "tester",
                "message": "review verdict",
            }
        )

    plan_body = (
        f"# IPD: Plan {id6} ({slug})\n\n"
        + (body if body is not None else _conforming_child_body()).strip("\n")
        + "\n"
    )
    path = RecordBuilder(repo_root).materialize(
        "ipd",
        id6=id6,
        fields=fields,
        body=plan_body,
        destination=rel_dest,
        message="created.",
        events=events or None,
        overwrite=True,
    )
    if record_coverage is not None:
        wres = coverage_record.write(
            path,
            record_coverage,
            quotes=("uncovered obligation",) if record_coverage == "fail" else (),
            repo=repo_root,
            commit=False,
        )
        assert wres.written, f"coverage_record.write failed: {wres}"
    return path


_DEFAULT_SPLIT_COVERAGE: Any = object()


def _build_valid_split_set(
    repo_root: Path,
    *,
    new_set_id: str = "revnew",
    orch_id6: str = "orc001",
    child_id6: str = "chl001",
    child_status: str = "to-review",
    orch_status: str = "to-review",
    child_deps: Any = "none",
    child_body: str | None = None,
    coverage_verdict: str | None = "pass",
    split_coverage_rows: Any = _DEFAULT_SPLIT_COVERAGE,
) -> tuple[Path, Path]:
    child_fname = f"20261208-{new_set_id}-01-{child_id6}-slice-one.ipd.md"
    child_path = _create_plan_record(
        repo_root,
        id6=child_id6,
        set_id=new_set_id,
        order=1,
        slug="slice-one",
        status=child_status,
        plan_role="child",
        item_dependencies=child_deps,
        body=child_body,
    )
    eff_cov_rows = (
        [("E-01", "covered", child_id6, "E-01")]
        if split_coverage_rows is _DEFAULT_SPLIT_COVERAGE
        else split_coverage_rows
    )
    orch_path = _create_plan_record(
        repo_root,
        id6=orch_id6,
        set_id=new_set_id,
        order=0,
        slug="coordinate-split",
        status=orch_status,
        plan_role="orchestrator",
        body=_conforming_orch_body(
            [(1, child_id6, child_fname)],
            split_coverage_rows=eff_cov_rows,
        ),
        record_coverage=coverage_verdict,
    )
    return orch_path, child_path


class ReviewSplitMatrixTests(unittest.TestCase):
    """Table-driven accumulate tests for eligibility, R6 parsing, and Set validation (P16)."""

    # (case, initial_status, pre_review_status, split_from, expected_eligible, expected_code, why)
    ELIGIBILITY_CASES: tuple[
        tuple[str, str | None, str | None, str | None, bool, str | None, str], ...
    ] = (
        (
            "to-review-clean",
            "to-review",
            "to-review",
            None,
            True,
            None,
            "an unapproved, never-split plan at to-review is eligible for automated splitting",
        ),
        (
            "reviewed-clean",
            "reviewed",
            "reviewed",
            None,
            True,
            None,
            "a previously reviewed non-approved plan with no split_from is eligible",
        ),
        (
            "approved-demoted-to-review",
            "approved",
            "to-review",
            None,
            False,
            "split-refused-approved",
            "a plan demoted to to-review at review start whose initial_status was approved must be refused (AC-12)",
        ),
        (
            "pre-review-approved-direct",
            "to-review",
            "approved",
            None,
            False,
            "split-refused-approved",
            "a plan whose pre-Prompt-1 metadata status was approved must be refused (AC-12)",
        ),
        (
            "state-approved-without-initial",
            None,
            "approved",
            None,
            False,
            "split-refused-approved",
            "a plan with pre_review_status approved and no initial_status must be refused",
        ),
        (
            "already-split-plan",
            "to-review",
            "to-review",
            "orig01",
            False,
            "split-refused-already-split",
            "a plan born from a prior split (split_from set) cannot be split again (spec Section 10 item 7)",
        ),
        (
            "approved-and-already-split",
            "approved",
            "to-review",
            "orig01",
            False,
            "split-refused-approved",
            "approved refusal takes precedence when both approved and split_from hold",
        ),
    )

    @pytest.mark.core
    def test_split_eligibility_matrix(self) -> None:
        failures: list[str] = []
        for (
            case,
            init_st,
            pre_st,
            split_from,
            exp_elig,
            exp_code,
            why,
        ) in self.ELIGIBILITY_CASES:
            fields: dict[str, Any] = {}
            if split_from is not None:
                fields["split_from"] = split_from
            state = SimpleNamespace(status=pre_st or "to-review", fields=fields)
            res = review_split.check_split_eligibility(
                pre_st, state, initial_status=init_st
            )
            if res.eligible != exp_elig or res.code != exp_code:
                failures.append(
                    f"[{case}] got eligible={res.eligible} code={res.code!r}, "
                    f"expected eligible={exp_elig} code={exp_code!r}; "
                    f"this row exists because: {why}"
                )
        self.assertEqual(
            failures,
            [],
            f"{len(failures)}/{len(self.ELIGIBILITY_CASES)} eligibility rows failed:\n"
            + "\n".join(failures),
        )

    # (case, review_text, expected_rec, expected_set, expected_children, why)
    R6_PARSE_CASES: tuple[tuple[str, str, bool, str | None, int, str], ...] = (
        (
            "explicit-yes-with-breakdown",
            (
                "## Round 1\n\n"
                "### Step R6\n"
                "- Checked: plan scope\n"
                "- Split-Recommended: yes\n"
                "- Proposed-Set: revnew\n"
                "- Orchestrator-Scope: coordinate split slices\n"
                "- Child-Plans:\n"
                "  - Order 01: core engine\n"
                "  - Order 02: runner wiring\n"
            ),
            True,
            "revnew",
            2,
            "explicit Split-Recommended: yes must extract set id and child boundaries",
        ),
        (
            "explicit-no",
            (
                "## Round 1\n\n"
                "### Step R6\n"
                "- Checked: plan scope\n"
                "- Split-Recommended: no\n"
                "- Result: no findings\n"
            ),
            False,
            None,
            0,
            "explicit Split-Recommended: no must never trigger a split",
        ),
        (
            "newer-round-overrides-older-round",
            (
                "## Round 1\n\n"
                "### Step R6\n"
                "- Checked: round 1\n"
                "- Split-Recommended: yes\n"
                "- Proposed-Set: oldsplit\n\n"
                "## Round 2\n\n"
                "### Step R6\n"
                "- Checked: round 2\n"
                "- Split-Recommended: no\n"
            ),
            False,
            None,
            0,
            "only the newest Round section governs whether a split is recommended",
        ),
        (
            "aw-split-set-shorthand",
            (
                "## Round 1\n\n"
                "### Step R6\n"
                "- Checked: decomposition\n"
                "AW-SPLIT: splitset\n"
            ),
            True,
            "splitset",
            0,
            "AW-SPLIT: <set-id> shorthand marker triggers split and supplies set id",
        ),
        (
            "prose-no-findings",
            (
                "## Round 1\n\n"
                "### Step R6\n"
                "- Checked: decomposition\n"
                "- Result: no findings; no split is recommended.\n"
            ),
            False,
            None,
            0,
            "negative prose without an explicit yes marker must not false-positive",
        ),
        (
            "findings-r6-split-fallback",
            (
                "## Round 1\n\n"
                "### Step R6\n"
                "- Checked: decomposition across three subsystems\n"
                "- Proposed-Set: subsys\n\n"
                "### Findings\n"
                "| ID | Severity | Finding |\n"
                "|---|---|---|\n"
                "| F-01 | High | R6 recommends split into a Set |\n"
            ),
            True,
            "subsys",
            0,
            "non-negated Step R6 with Proposed-Set and Findings R6 split row triggers split",
        ),
    )

    @pytest.mark.core
    def test_r6_split_recommendation_detection_matrix(self) -> None:
        failures: list[str] = []
        for (
            case,
            review_text,
            exp_rec,
            exp_set,
            exp_children,
            why,
        ) in self.R6_PARSE_CASES:
            res = review_split.extract_r6_split_recommendation(review_text)
            if (
                res.recommended != exp_rec
                or res.proposed_set_id != exp_set
                or len(res.child_boundaries) != exp_children
            ):
                failures.append(
                    f"[{case}] got rec={res.recommended} set={res.proposed_set_id!r} "
                    f"children={len(res.child_boundaries)}, expected rec={exp_rec} "
                    f"set={exp_set!r} children={exp_children}; "
                    f"this row exists because: {why}"
                )
        self.assertEqual(
            failures,
            [],
            f"{len(failures)}/{len(self.R6_PARSE_CASES)} R6 parse rows failed:\n"
            + "\n".join(failures),
        )

    # (case, setup_kind, expected_valid, expected_needle, why)
    VALIDATION_CASES: tuple[tuple[str, str, bool, str, str], ...] = (
        (
            "valid-complete-set",
            "valid",
            True,
            "",
            "a complete review-ready Set with passing author lint, carrier, and coverage passes",
        ),
        (
            "reuses-original-set-id",
            "same-orig-set",
            False,
            "distinct from original set id",
            "the split Set must use a new set id distinct from original_set_id",
        ),
        (
            "reuses-existing-set-orchestrator",
            "existing-orch",
            False,
            "already has an existing orchestrator",
            "a set id already owned by an existing Set orchestrator must be rejected",
        ),
        (
            "set-id-exceeds-24-chars",
            "long-setid",
            False,
            "24-character maximum",
            "set ids longer than 24 characters are refused by the naming contract",
        ),
        (
            "child-not-to-review",
            "draft-child",
            False,
            "expected 'to-review'",
            "every plan in the split Set must be set to to-review before retirement",
        ),
        (
            "missing-orchestrator",
            "no-orch",
            False,
            "exactly 1 Order-00 orchestrator",
            "a split Set without an Order-00 orchestrator must be rejected",
        ),
        (
            "missing-children",
            "no-child",
            False,
            "at least 1 Order-01+ child plan",
            "a split Set with zero child plans must be rejected",
        ),
        (
            "child-fails-author-lint",
            "lint-fail",
            False,
            "failed author lint",
            "a plan with TODO placeholders or missing V-items fails author lint",
        ),
        (
            "child-fails-durable-carrier",
            "carrier-fail",
            False,
            "failed durable carrier check",
            "an uncarried deferred obligation must be rejected by evaluate_durable_carrier",
        ),
        (
            "orchestrator-missing-coverage",
            "coverage-absent",
            False,
            "failed readiness/coverage",
            "an orchestrator without a recorded passing coverage check fails review_readiness",
        ),
        (
            "orchestrator-failing-coverage",
            "coverage-fail",
            False,
            "failed readiness/coverage",
            "an orchestrator with a failing coverage verdict fails review_readiness",
        ),
    )

    def test_validate_split_set_matrix(self) -> None:
        failures: list[str] = []
        for case, setup_kind, exp_valid, exp_needle, why in self.VALIDATION_CASES:
            with tempfile.TemporaryDirectory(prefix=f"aw_split_val_{case}_") as td:
                repo = Path(td)
                (repo / ".aw" / "records" / "plans" / "pending").mkdir(
                    parents=True, exist_ok=True
                )
                orig_set = "origset"
                new_set = "revnew"
                paths: list[Path] = []

                if setup_kind == "valid":
                    orch, ch = _build_valid_split_set(repo, new_set_id=new_set)
                    paths = [orch, ch]
                elif setup_kind == "same-orig-set":
                    new_set = orig_set
                    orch, ch = _build_valid_split_set(repo, new_set_id=new_set)
                    paths = [orch, ch]
                elif setup_kind == "existing-orch":
                    _create_plan_record(
                        repo,
                        id6="exo001",
                        set_id=new_set,
                        order=0,
                        slug="existing-orch",
                        status="approved",
                        plan_role="orchestrator",
                        body=_conforming_orch_body(
                            [(1, "exc001", f"20261208-{new_set}-01-exc001-old.ipd.md")]
                        ),
                    )
                    orch, ch = _build_valid_split_set(
                        repo, new_set_id=new_set, orch_id6="orc002", child_id6="chl002"
                    )
                    paths = [orch, ch]
                elif setup_kind == "long-setid":
                    new_set = "thissetidiswaytoolong25ch"
                    orch, ch = _build_valid_split_set(repo, new_set_id=new_set)
                    paths = [orch, ch]
                elif setup_kind == "draft-child":
                    orch, ch = _build_valid_split_set(
                        repo, new_set_id=new_set, child_status="draft"
                    )
                    paths = [orch, ch]
                elif setup_kind == "no-orch":
                    ch = _create_plan_record(
                        repo,
                        id6="chl001",
                        set_id=new_set,
                        order=1,
                        slug="only-child",
                        status="to-review",
                    )
                    paths = [ch]
                elif setup_kind == "no-child":
                    orch = _create_plan_record(
                        repo,
                        id6="orc001",
                        set_id=new_set,
                        order=0,
                        slug="only-orch",
                        status="to-review",
                        plan_role="orchestrator",
                        body=_conforming_orch_body([]),
                        record_coverage="pass",
                    )
                    paths = [orch]
                elif setup_kind == "lint-fail":
                    orch, ch = _build_valid_split_set(
                        repo,
                        new_set_id=new_set,
                        child_body=_conforming_child_body(
                            todo_placeholder=True, missing_v=True
                        ),
                    )
                    paths = [orch, ch]
                elif setup_kind == "carrier-fail":
                    orch, ch = _build_valid_split_set(
                        repo,
                        new_set_id=new_set,
                        child_body=_conforming_child_body(
                            deferred="- Deferred feature without any carrier field."
                        ),
                    )
                    paths = [orch, ch]
                elif setup_kind == "coverage-absent":
                    orch, ch = _build_valid_split_set(
                        repo, new_set_id=new_set, coverage_verdict=None
                    )
                    paths = [orch, ch]
                elif setup_kind == "coverage-fail":
                    orch, ch = _build_valid_split_set(
                        repo, new_set_id=new_set, coverage_verdict="fail"
                    )
                    paths = [orch, ch]

                res = review_split.validate_split_set(
                    repo, new_set, paths, original_set_id=orig_set
                )
                joined = " | ".join(res.errors)
                if res.valid != exp_valid or (exp_needle and exp_needle not in joined):
                    failures.append(
                        f"[{case}] got valid={res.valid} errors={res.errors!r}, "
                        f"expected valid={exp_valid} needle={exp_needle!r}; "
                        f"this row exists because: {why}"
                    )
        self.assertEqual(
            failures,
            [],
            f"{len(failures)}/{len(self.VALIDATION_CASES)} validation rows failed:\n"
            + "\n".join(failures),
        )

    def test_validate_split_set_with_original_text_covering_and_empty_map(self) -> None:
        with tempfile.TemporaryDirectory(prefix="aw_split_val_orig_") as td:
            repo = Path(td)
            orig_path = _create_plan_record(
                repo,
                id6="orig01",
                set_id="origset",
                order=1,
                slug="orig-plan",
                status="to-review",
            )
            orig_text = orig_path.read_text(encoding="utf-8")

            # Default covering map is valid and populates coverage_mapping.
            orch_ok, ch_ok = _build_valid_split_set(
                repo, new_set_id="revok", orch_id6="orc001", child_id6="chl001"
            )
            res_ok = review_split.validate_split_set(
                repo,
                "revok",
                [orch_ok, ch_ok],
                original_set_id="origset",
                original_text=orig_text,
                original_id6="orig01",
            )
            self.assertTrue(res_ok.valid, res_ok.errors)
            self.assertEqual(
                res_ok.coverage_mapping,
                (("E-01", "covered", "chl001", "E-01"),),
            )

            # Empty coverage map fails with a `split coverage:` error.
            orch_empty, ch_empty = _build_valid_split_set(
                repo,
                new_set_id="revemp",
                orch_id6="orc002",
                child_id6="chl002",
                split_coverage_rows=[],
            )
            res_empty = review_split.validate_split_set(
                repo,
                "revemp",
                [orch_empty, ch_empty],
                original_set_id="origset",
                original_text=orig_text,
                original_id6="orig01",
            )
            self.assertFalse(res_empty.valid)
            self.assertEqual(res_empty.coverage_mapping, ())
            self.assertTrue(
                any(
                    err.startswith("split coverage:") and "E-01" in err
                    for err in res_empty.errors
                ),
                res_empty.errors,
            )

    @pytest.mark.core
    def test_render_split_authoring_prompt_steps_with_and_without_dependencies(
        self,
    ) -> None:
        rec = review_split.SplitRecommendation(
            recommended=True,
            proposed_set_id="revnew",
            orchestrator_scope="coordinate slices",
            child_boundaries=("Order 01: core",),
        )
        with_deps = review_split.render_split_authoring_prompt(
            original_id6="orig01",
            original_rel=".aw/records/plans/pending/20261208-origset-01-orig01-big.ipd.md",
            original_set_id="origset",
            original_dependencies="executed:preq01",
            recommendation=rec,
        )
        self.assertIn(
            "3. Carry every one of the original plan's prerequisites (`executed:preq01`)",
            with_deps,
        )
        self.assertIn("EVERY new child plan", with_deps)
        self.assertIn("4. Add a `## Split coverage` section", with_deps)
        self.assertIn("7. Do NOT modify `orig01`", with_deps)
        self.assertIn("8. End your reply with `AW-SPLIT-SET: <new-set-id>`", with_deps)

        without_deps = review_split.render_split_authoring_prompt(
            original_id6="orig01",
            original_rel=".aw/records/plans/pending/20261208-origset-01-orig01-big.ipd.md",
            original_set_id="origset",
            original_dependencies="none",
            recommendation=rec,
        )
        self.assertNotIn(
            "Carry every one of the original plan's prerequisites", without_deps
        )
        self.assertIn("3. Add a `## Split coverage` section", without_deps)
        self.assertIn("6. Do NOT modify `orig01`", without_deps)
        self.assertIn(
            "7. End your reply with `AW-SPLIT-SET: <new-set-id>`", without_deps
        )


class ReviewSplitTransactionTests(unittest.TestCase):
    """Behavioral transaction, carrier closability, dependency rewrite, and rollback tests."""

    def _make_split_repo(self, td: str) -> dict[str, Any]:
        repo = Path(td)
        _init_git_repo(repo)
        rb = RecordBuilder(repo)
        # Create a release, backlog item, spec, and prerequisite plan so lineage & gates are real.
        rb.release(
            id6="rel001",
            version="1.0.0",
            status="planned",
            summary="Next release",
            when="2026-12-08",
        )
        bkl_path = rb.backlog(
            id6="bkl001",
            slug="split-work",
            status="graduated",
            blocks_release="next",
            when="2026-12-08",
        )
        rb.spec(
            id6="spc001",
            slug="split-spec",
            status="approved",
            when="2026-12-08",
        )
        _create_plan_record(
            repo,
            id6="preq01",
            set_id="prereq",
            order=1,
            slug="prereq-plan",
            status="executed",
            disposition="executed",
        )
        orig_fname = "20261208-origset-01-orig01-big-plan.ipd.md"
        orig_orch_path = _create_plan_record(
            repo,
            id6="oorc01",
            set_id="origset",
            order=0,
            slug="orig-orch",
            status="reviewed",
            plan_role="orchestrator",
            body=_conforming_orch_body([(1, "orig01", orig_fname)]),
        )
        orig_path = _create_plan_record(
            repo,
            id6="orig01",
            set_id="origset",
            order=1,
            slug="big-plan",
            status="reviewed",
            readiness="no-go",
            from_backlog="bkl001",
            from_spec="spc001",
            blocks_release="next",
            item_dependencies="executed:preq01",
        )
        dep_str_path = _create_plan_record(
            repo,
            id6="dep001",
            set_id="downst",
            order=1,
            slug="dep-string",
            status="to-review",
            item_dependencies="executed:orig01, exists:ipd:preq01",
        )
        dep_struct_path = _create_plan_record(
            repo,
            id6="dep002",
            set_id="downst",
            order=2,
            slug="dep-structured",
            status="to-review",
            item_dependencies=[
                {
                    "condition": "executed",
                    "target_type": "plans",
                    "required_status": None,
                    "target_id6": "orig01",
                    "raw": "executed:orig01",
                }
            ],
        )
        _git_commit_all(repo, "seed test repository")
        return {
            "repo": repo,
            "bkl_path": bkl_path,
            "orig_path": orig_path,
            "orig_orch_path": orig_orch_path,
            "dep_str_path": dep_str_path,
            "dep_struct_path": dep_struct_path,
        }

    def test_apply_split_graph_transfer_dependencies_and_carrier_closability(
        self,
    ) -> None:
        """Not tabulated: exercises multi-step graph transfer, retirement, and backlog closure sequence."""
        with tempfile.TemporaryDirectory(prefix="aw_split_tx_") as td:
            fx = self._make_split_repo(td)
            repo: Path = fx["repo"]
            bkl_path: Path = fx["bkl_path"]
            orch_path, child_path = _build_valid_split_set(
                repo,
                new_set_id="revnew",
                orch_id6="norc01",
                child_id6="nchl01",
                child_deps="executed:preq01",
            )

            val = review_split.validate_split_set(
                repo, "revnew", [orch_path, child_path], original_set_id="origset"
            )
            self.assertTrue(val.valid, val.errors)

            res = review_split.apply_split_graph_and_retire(
                repo,
                "orig01",
                "revnew",
                [orch_path, child_path],
                "norc01",
                actor="tester/split",
                coverage_evidence=_covered_evidence(fx["orig_path"], "orig01"),
            )
            self.assertEqual(res.orchestrator_id6, "norc01")
            self.assertEqual(res.child_id6s, ("nchl01",))
            self.assertEqual(set(res.rewritten_dependents), {"dep001", "dep002"})

            ctx = artifact_meta.legacy_context(repo)
            artifact_meta.drop_scan_freshness()

            # 1. Original plan is retired to superseded/ with RETIRED banner and provenance unset.
            sup_path = (
                repo
                / ".aw"
                / "records"
                / "plans"
                / "superseded"
                / "20261208-origset-01-orig01-big-plan.ipd.md"
            )
            self.assertTrue(sup_path.is_file())
            self.assertFalse(fx["orig_path"].exists())
            self.assertTrue(artifact_audit._has_retired_banner(sup_path))
            self.assertIn("split into Set revnew", sup_path.read_text(encoding="utf-8"))

            orig_st = artifact_meta.read("orig01", project_context=ctx)
            self.assertEqual(orig_st.status, "superseded")
            for fld in ("from_backlog", "from_spec", "blocks_release"):
                self.assertIsNone(orig_st.fields.get(fld), f"{fld} not unset on orig01")

            # 2. New Set plans carry transferred provenance, release gate, and split_from.
            for nid in ("norc01", "nchl01"):
                nst = artifact_meta.read(nid, project_context=ctx)
                self.assertEqual(nst.fields.get("from_backlog"), "bkl001")
                self.assertEqual(nst.fields.get("from_spec"), "spc001")
                self.assertEqual(nst.fields.get("blocks_release"), "next")
                self.assertEqual(nst.fields.get("split_from"), "orig01")

            # 3. Both string and structured dependent plans now reference executed:norc01.
            dep1_st = artifact_meta.read("dep001", project_context=ctx)
            self.assertEqual(
                dep1_st.fields.get("item_dependencies"),
                "executed:norc01, exists:ipd:preq01",
            )
            dep2_st = artifact_meta.read("dep002", project_context=ctx)
            dep2_val = dep2_st.fields.get("item_dependencies")
            self.assertIsInstance(dep2_val, list)
            self.assertEqual(dep2_val[0]["target_id6"], "norc01")
            self.assertEqual(dep2_val[0]["raw"], "executed:norc01")

            # 4. AC-11 carrier closability: once new Set plans execute, backlog item bkl001 closes cleanly.
            executed_dir = repo / ".aw" / "records" / "plans" / "executed"
            executed_dir.mkdir(parents=True, exist_ok=True)
            for nid, np in (("norc01", orch_path), ("nchl01", child_path)):
                dest_exec = executed_dir / np.name
                artifact_meta.append(
                    nid,
                    [
                        {
                            "op": "review",
                            "round": 1,
                            "review_kind": "gate",
                            "verdict": "APPROVE",
                            "readiness": "go",
                            "review_depth": "simple",
                            "observed_day": "2026-12-08",
                            "reviewer": "tester",
                            "message": "approved for carrier check",
                        },
                        {"op": "transition", "from": "to-review", "to": "reviewed"},
                        {"op": "transition", "from": "reviewed", "to": "approved"},
                        {
                            "op": "transition",
                            "from": "approved",
                            "to": "executed",
                            "path": f"plans/executed/{np.name}",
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
                    ],
                    project_context=ctx,
                    actor={"tool": "test"},
                    by_human=True,
                    message="executed for carrier check",
                )
                self.assertTrue(dest_exec.is_file())
                self.assertTrue(check_engine._carrier_is_executed(dest_exec))

            artifact_meta.drop_scan_freshness()
            # Superseded original is no longer a carrier of bkl001; only executed new plans are.
            carriers = check_engine.find_from_backlog_artifacts(repo, "bkl001")
            carrier_names = {p.name for p, _br in carriers}
            self.assertNotIn(sup_path.name, carrier_names)
            self.assertIn(orch_path.name, carrier_names)
            self.assertIn(child_path.name, carrier_names)
            self.assertTrue(
                all(check_engine._carrier_is_executed(p) for p, _ in carriers)
            )

            close_verdict = check_engine.evaluate_blocking_close(repo, bkl_path, "done")
            self.assertTrue(
                close_verdict.legitimate,
                f"expected bkl001 closable after new plans executed, got: {close_verdict}",
            )

    def test_apply_split_rollback_on_retirement_failure(self) -> None:
        """Not tabulated: tests exact reverse-order rollback across files and metadata logs."""
        with tempfile.TemporaryDirectory(prefix="aw_split_rb_retire_") as td:
            fx = self._make_split_repo(td)
            repo: Path = fx["repo"]
            meta_dir = repo / ".aw" / "records" / "meta"
            orig_bytes_before = fx["orig_path"].read_bytes()
            orig_log_before = (meta_dir / "orig01.jsonl").read_bytes()
            orig_orch_log_before = (meta_dir / "oorc01.jsonl").read_bytes()
            dep1_log_before = (meta_dir / "dep001.jsonl").read_bytes()
            dep2_log_before = (meta_dir / "dep002.jsonl").read_bytes()

            orch_path, child_path = _build_valid_split_set(
                repo,
                new_set_id="revnew",
                orch_id6="norc01",
                child_id6="nchl01",
                child_deps="executed:preq01",
            )
            sup_partial = (
                repo / ".aw" / "records" / "plans" / "superseded" / fx["orig_path"].name
            )

            def _failing_retire(_root: Path, _id6: str, _msg: str, _actor: str) -> int:
                # Simulate a partial retirement that wrote a superseded copy and modified original
                # orchestrator log before failing with exit code 1.
                sup_partial.parent.mkdir(parents=True, exist_ok=True)
                sup_partial.write_text("partial superseded copy\n", encoding="utf-8")
                (meta_dir / "oorc01.jsonl").write_bytes(
                    orig_orch_log_before + b'{"partial":true}\n'
                )
                return 1

            with self.assertRaises(RuntimeError):
                review_split.apply_split_graph_and_retire(
                    repo,
                    "orig01",
                    "revnew",
                    [orch_path, child_path],
                    "norc01",
                    actor="tester/split",
                    retire_fn=_failing_retire,
                    coverage_evidence=_covered_evidence(fx["orig_path"], "orig01"),
                )

            # Zero orphan files and partial superseded copy deleted.
            self.assertFalse(orch_path.exists())
            self.assertFalse(child_path.exists())
            self.assertFalse((meta_dir / "norc01.jsonl").exists())
            self.assertFalse((meta_dir / "nchl01.jsonl").exists())
            self.assertFalse(sup_partial.exists())

            # Original plan and every snapshotted log restored byte-identically.
            self.assertTrue(fx["orig_path"].is_file())
            self.assertEqual(fx["orig_path"].read_bytes(), orig_bytes_before)
            self.assertEqual((meta_dir / "orig01.jsonl").read_bytes(), orig_log_before)
            self.assertEqual(
                (meta_dir / "oorc01.jsonl").read_bytes(), orig_orch_log_before
            )
            self.assertEqual((meta_dir / "dep001.jsonl").read_bytes(), dep1_log_before)
            self.assertEqual((meta_dir / "dep002.jsonl").read_bytes(), dep2_log_before)

            ctx = artifact_meta.legacy_context(repo)
            restored = artifact_meta.read("orig01", project_context=ctx)
            self.assertEqual(restored.status, "reviewed")
            self.assertEqual(restored.fields.get("from_backlog"), "bkl001")
            self.assertEqual(restored.fields.get("blocks_release"), "next")

    def test_apply_split_rollback_on_graph_mutation_failure(self) -> None:
        """Not tabulated: tests rollback when an artifact_meta.append fails mid-transaction."""
        with tempfile.TemporaryDirectory(prefix="aw_split_rb_graph_") as td:
            fx = self._make_split_repo(td)
            repo: Path = fx["repo"]
            meta_dir = repo / ".aw" / "records" / "meta"
            orig_log_before = (meta_dir / "orig01.jsonl").read_bytes()
            dep1_log_before = (meta_dir / "dep001.jsonl").read_bytes()

            orch_path, child_path = _build_valid_split_set(
                repo,
                new_set_id="revnew",
                orch_id6="norc01",
                child_id6="nchl01",
                child_deps="executed:preq01",
            )

            real_append = artifact_meta.append
            calls = {"n": 0}

            def _fail_on_third(*args: Any, **kwargs: Any) -> dict[str, Any]:
                calls["n"] += 1
                if calls["n"] == 3:
                    return {"committed": False, "error": "simulated append I/O error"}
                return real_append(*args, **kwargs)

            with mock.patch.object(artifact_meta, "append", side_effect=_fail_on_third):
                with self.assertRaises(RuntimeError):
                    review_split.apply_split_graph_and_retire(
                        repo,
                        "orig01",
                        "revnew",
                        [orch_path, child_path],
                        "norc01",
                        actor="tester/split",
                        coverage_evidence=_covered_evidence(fx["orig_path"], "orig01"),
                    )

            self.assertFalse(orch_path.exists())
            self.assertFalse(child_path.exists())
            self.assertFalse((meta_dir / "norc01.jsonl").exists())
            self.assertFalse((meta_dir / "nchl01.jsonl").exists())
            self.assertEqual((meta_dir / "orig01.jsonl").read_bytes(), orig_log_before)
            self.assertEqual((meta_dir / "dep001.jsonl").read_bytes(), dep1_log_before)

    def test_apply_split_rollback_on_missing_original_prerequisite(self) -> None:
        """Not tabulated: tests rollback when new children omit a prerequisite from original."""
        with tempfile.TemporaryDirectory(prefix="aw_split_rb_prereq_") as td:
            fx = self._make_split_repo(td)
            repo: Path = fx["repo"]
            meta_dir = repo / ".aw" / "records" / "meta"
            orig_log_before = (meta_dir / "orig01.jsonl").read_bytes()

            # New child omits executed:preq01 which orig01 requires.
            orch_path, child_path = _build_valid_split_set(
                repo,
                new_set_id="revnew",
                orch_id6="norc01",
                child_id6="nchl01",
                child_deps="none",
            )

            with self.assertRaisesRegex(ValueError, "original prerequisite"):
                review_split.apply_split_graph_and_retire(
                    repo,
                    "orig01",
                    "revnew",
                    [orch_path, child_path],
                    "norc01",
                    actor="tester/split",
                    coverage_evidence=_covered_evidence(fx["orig_path"], "orig01"),
                )

            self.assertFalse(orch_path.exists())
            self.assertFalse(child_path.exists())
            self.assertFalse((meta_dir / "norc01.jsonl").exists())
            self.assertFalse((meta_dir / "nchl01.jsonl").exists())
            self.assertTrue(fx["orig_path"].is_file())
            self.assertEqual((meta_dir / "orig01.jsonl").read_bytes(), orig_log_before)

    def test_apply_split_refuses_weaker_same_target_prerequisite_edge(self) -> None:
        """One child carrying exists:ipd:preq01 for original executed:preq01 is refused."""
        with tempfile.TemporaryDirectory(prefix="aw_split_rb_weak_prereq_") as td:
            fx = self._make_split_repo(td)
            repo: Path = fx["repo"]
            meta_dir = repo / ".aw" / "records" / "meta"
            orig_bytes_before = fx["orig_path"].read_bytes()
            orig_log_before = (meta_dir / "orig01.jsonl").read_bytes()
            dep1_log_before = (meta_dir / "dep001.jsonl").read_bytes()

            orch_path, child_path = _build_valid_split_set(
                repo,
                new_set_id="revnew",
                orch_id6="norc01",
                child_id6="nchl01",
                child_deps="exists:ipd:preq01",
            )

            with self.assertRaisesRegex(
                ValueError,
                r"original prerequisite\(s\) not carried.*nchl01.*executed:preq01",
            ):
                review_split.apply_split_graph_and_retire(
                    repo,
                    "orig01",
                    "revnew",
                    [orch_path, child_path],
                    "norc01",
                    actor="tester/split",
                    coverage_evidence=_covered_evidence(fx["orig_path"], "orig01"),
                )

            self.assertFalse(orch_path.exists())
            self.assertFalse(child_path.exists())
            self.assertFalse((meta_dir / "norc01.jsonl").exists())
            self.assertFalse((meta_dir / "nchl01.jsonl").exists())
            self.assertTrue(fx["orig_path"].is_file())
            self.assertEqual(fx["orig_path"].read_bytes(), orig_bytes_before)
            self.assertEqual((meta_dir / "orig01.jsonl").read_bytes(), orig_log_before)
            self.assertEqual((meta_dir / "dep001.jsonl").read_bytes(), dep1_log_before)

    def test_apply_split_refuses_when_one_of_two_children_omits_prerequisite(
        self,
    ) -> None:
        """Two children where only one carries executed:preq01 is refused naming the other."""
        with tempfile.TemporaryDirectory(prefix="aw_split_rb_partial_prereq_") as td:
            fx = self._make_split_repo(td)
            repo: Path = fx["repo"]
            meta_dir = repo / ".aw" / "records" / "meta"
            orig_bytes_before = fx["orig_path"].read_bytes()
            orig_log_before = (meta_dir / "orig01.jsonl").read_bytes()

            ch1_fname = "20261208-revnew-01-nchl01-slice-one.ipd.md"
            ch2_fname = "20261208-revnew-02-nchl02-slice-two.ipd.md"
            ch1_path = _create_plan_record(
                repo,
                id6="nchl01",
                set_id="revnew",
                order=1,
                slug="slice-one",
                status="to-review",
                item_dependencies="executed:preq01",
            )
            ch2_path = _create_plan_record(
                repo,
                id6="nchl02",
                set_id="revnew",
                order=2,
                slug="slice-two",
                status="to-review",
                item_dependencies="none",
            )
            orch_path = _create_plan_record(
                repo,
                id6="norc01",
                set_id="revnew",
                order=0,
                slug="coordinate-split",
                status="to-review",
                plan_role="orchestrator",
                body=_conforming_orch_body(
                    [(1, "nchl01", ch1_fname), (2, "nchl02", ch2_fname)],
                    split_coverage_rows=[("E-01", "covered", "nchl01", "E-01")],
                ),
                record_coverage="pass",
            )

            with self.assertRaises(ValueError) as exc_ctx:
                review_split.apply_split_graph_and_retire(
                    repo,
                    "orig01",
                    "revnew",
                    [orch_path, ch1_path, ch2_path],
                    "norc01",
                    actor="tester/split",
                    coverage_evidence=_covered_evidence(fx["orig_path"], "orig01"),
                )
            msg = str(exc_ctx.exception)
            self.assertIn("original prerequisite(s) not carried", msg)
            self.assertIn("nchl02", msg)
            self.assertIn("executed:preq01", msg)
            self.assertNotIn("nchl01", msg)

            for p in (orch_path, ch1_path, ch2_path):
                self.assertFalse(p.exists())
            for lid in ("norc01", "nchl01", "nchl02"):
                self.assertFalse((meta_dir / f"{lid}.jsonl").exists())
            self.assertEqual(fx["orig_path"].read_bytes(), orig_bytes_before)
            self.assertEqual((meta_dir / "orig01.jsonl").read_bytes(), orig_log_before)

    def test_apply_split_accepts_when_both_children_carry_exact_prerequisite(
        self,
    ) -> None:
        """Two children carrying executed:preq01 (string and legacy-plural structured) pass."""
        with tempfile.TemporaryDirectory(prefix="aw_split_both_prereq_") as td:
            fx = self._make_split_repo(td)
            repo: Path = fx["repo"]

            ch1_fname = "20261208-revnew-01-nchl01-slice-one.ipd.md"
            ch2_fname = "20261208-revnew-02-nchl02-slice-two.ipd.md"
            ch1_path = _create_plan_record(
                repo,
                id6="nchl01",
                set_id="revnew",
                order=1,
                slug="slice-one",
                status="to-review",
                item_dependencies="executed:preq01",
            )
            ch2_path = _create_plan_record(
                repo,
                id6="nchl02",
                set_id="revnew",
                order=2,
                slug="slice-two",
                status="to-review",
                item_dependencies=[
                    {
                        "condition": "executed",
                        "target_type": "plans",
                        "required_status": None,
                        "target_id6": "preq01",
                        "raw": "executed:preq01",
                    }
                ],
            )
            orch_path = _create_plan_record(
                repo,
                id6="norc01",
                set_id="revnew",
                order=0,
                slug="coordinate-split",
                status="to-review",
                plan_role="orchestrator",
                body=_conforming_orch_body(
                    [(1, "nchl01", ch1_fname), (2, "nchl02", ch2_fname)],
                    split_coverage_rows=[("E-01", "covered", "nchl01", "E-01")],
                ),
                record_coverage="pass",
            )

            res = review_split.apply_split_graph_and_retire(
                repo,
                "orig01",
                "revnew",
                [orch_path, ch1_path, ch2_path],
                "norc01",
                actor="tester/split",
                coverage_evidence=_covered_evidence(fx["orig_path"], "orig01"),
            )
            self.assertEqual(set(res.child_id6s), {"nchl01", "nchl02"})

            ctx = artifact_meta.legacy_context(repo)
            artifact_meta.drop_scan_freshness()
            st1 = artifact_meta.read("nchl01", project_context=ctx)
            st2 = artifact_meta.read("nchl02", project_context=ctx)
            self.assertEqual(st1.fields.get("item_dependencies"), "executed:preq01")
            dep2_decl, dep2_edges = artifact_meta.parse_item_dependencies_field(
                st2.fields.get("item_dependencies")
            )
            self.assertEqual(dep2_decl, "listed")
            self.assertEqual(dep2_edges[0]["raw"], "executed:preq01")

    def test_apply_split_refuses_missing_mismatched_and_stale_coverage_evidence(
        self,
    ) -> None:
        """Missing, mismatched-id6, and stale coverage evidence refuse and roll back cleanly."""
        cases = ("missing", "mismatched_id6", "stale_digest")
        for case_name in cases:
            with tempfile.TemporaryDirectory(prefix=f"aw_split_cov_{case_name}_") as td:
                fx = self._make_split_repo(td)
                repo: Path = fx["repo"]
                meta_dir = repo / ".aw" / "records" / "meta"
                orig_path: Path = fx["orig_path"]
                orig_log_before = (meta_dir / "orig01.jsonl").read_bytes()
                dep1_log_before = (meta_dir / "dep001.jsonl").read_bytes()

                orch_path, child_path = _build_valid_split_set(
                    repo,
                    new_set_id="revnew",
                    orch_id6="norc01",
                    child_id6="nchl01",
                    child_deps="executed:preq01",
                )

                if case_name == "missing":
                    ev: split_coverage.SplitCoverageEvidence | None = None
                elif case_name == "mismatched_id6":
                    ev = _covered_evidence(orig_path, "other1")
                else:
                    ev = _covered_evidence(orig_path, "orig01")
                    orig_path.write_text(
                        orig_path.read_text(encoding="utf-8")
                        + "\n<!-- edited after judgment -->\n",
                        encoding="utf-8",
                    )

                orig_bytes_before = orig_path.read_bytes()

                with self.assertRaisesRegex(
                    ValueError, "split coverage not established"
                ):
                    review_split.apply_split_graph_and_retire(
                        repo,
                        "orig01",
                        "revnew",
                        [orch_path, child_path],
                        "norc01",
                        actor="tester/split",
                        coverage_evidence=ev,
                    )

                self.assertFalse(orch_path.exists(), case_name)
                self.assertFalse(child_path.exists(), case_name)
                self.assertFalse((meta_dir / "norc01.jsonl").exists(), case_name)
                self.assertFalse((meta_dir / "nchl01.jsonl").exists(), case_name)
                self.assertTrue(orig_path.is_file(), case_name)
                self.assertEqual(orig_path.read_bytes(), orig_bytes_before, case_name)
                self.assertEqual(
                    (meta_dir / "orig01.jsonl").read_bytes(),
                    orig_log_before,
                    case_name,
                )
                self.assertEqual(
                    (meta_dir / "dep001.jsonl").read_bytes(),
                    dep1_log_before,
                    case_name,
                )

                ctx = artifact_meta.legacy_context(repo)
                artifact_meta.drop_scan_freshness()
                restored = artifact_meta.read("orig01", project_context=ctx)
                self.assertEqual(
                    restored.fields.get("from_backlog"), "bkl001", case_name
                )
                self.assertEqual(restored.fields.get("from_spec"), "spc001", case_name)
                self.assertEqual(
                    restored.fields.get("blocks_release"), "next", case_name
                )


class ReviewSplitRunnerHookTests(unittest.TestCase):
    """Scripted-host runner tests for automated post-review split across oc and agy hosts."""

    _HOSTS = (
        ("oc", runner_shared.OC_HOST_LABELS),
        ("agy", runner_shared.AGY_HOST_LABELS),
    )

    def _run_scripted_review(
        self,
        repo: Path,
        *,
        host_labels: Any,
        plan_path: Path,
        plan_id6: str,
        initial_status: str = "to-review",
        split_handler: Any = None,
        r6_recommends_split: bool = True,
        split_coverage_asker: Any = None,
    ) -> dict[str, Any]:
        run_dir = repo / ".aw" / "state" / "runs" / "test-split-run"
        (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
        rel_plan = str(plan_path.relative_to(repo)).replace("\\", "/")

        item: dict[str, Any] = {
            "position": 1,
            "id6": plan_id6,
            "setid": "origset",
            "action": "review",
            "status": "in-progress",
            "initial_status": initial_status,
            "configured_file": rel_plan,
        }
        attempt: dict[str, Any] = {"attempt": 1, "started_at": "2026-12-08T00:00:00Z"}
        item["attempts"] = [attempt]
        state: dict[str, Any] = {
            "run_id": "test-split-run",
            "options": {
                "review_mode": "steps",
                "review_variant": "grouped-6",
                "quick_pipeline": False,
            },
            "queue": [item],
        }
        prompt_path = run_dir / "seed-prompt.md"
        prompt_path.write_text("seed\n", encoding="utf-8")

        rev_file = (
            repo
            / ".aw"
            / "records"
            / "reviews"
            / f"20261208-origset-01-{plan_id6}-big-plan.review.md"
        )
        rev_file.parent.mkdir(parents=True, exist_ok=True)

        dispatched_suffixes: list[str] = []
        turn_counter = {"n": 0}

        def _append_review_section(text_chunk: str) -> None:
            cur = rev_file.read_text(encoding="utf-8") if rev_file.is_file() else ""
            if not cur:
                cur = (
                    artifact_meta.render_review_mirror(plan_id6, "ipd")
                    + f"# Review: {plan_id6}\n\n"
                    + "## Round 1\n\n"
                )
            rev_file.write_text(cur + text_chunk, encoding="utf-8")

        def _write_log(log_p: Path, reply_text: str) -> None:
            log_p.parent.mkdir(parents=True, exist_ok=True)
            log_p.write_text(reply_text + "\n", encoding="utf-8")

        def _spawn_executor(
            p_path: Path,
            work_dir: str | None,
            tracker: Any,
            pl_path: Path,
            att_no: int,
            sid: str | None,
            use_continue: bool,
        ) -> tuple[int, str | None, Path, list[str]]:
            turn_counter["n"] += 1
            dispatched_suffixes.append("prompt-1")
            _append_review_section(
                "### Proofreading\n\nNo defects.\n\n"
                "### Step T\n- Checked: tier questions\n"
                "1. no\n2. no\n3. yes\n4. yes\n5. yes\n\n"
            )
            lp = run_dir / "sessions" / f"turn-{turn_counter['n']:02d}.jsonl"
            _write_log(lp, "Rated complex.\nAW-TIER: complex")
            return 0, "sess-split-001", lp, ["scripted"]

        def _spawn_followup(req: Any) -> tuple[int, str | None, Path, list[str]]:
            turn_counter["n"] += 1
            suffix = str(getattr(req, "log_suffix", "") or "")
            dispatched_suffixes.append(suffix)
            lp = run_dir / "sessions" / f"turn-{turn_counter['n']:02d}-{suffix}.jsonl"
            if suffix.endswith("-split"):
                if split_handler is not None:
                    rc_s, reply_s = split_handler(Path(req.work_dir or repo), req)
                else:
                    rc_s, reply_s = 0, "AW-SPLIT-SET: revnew"
                _write_log(lp, reply_s)
                return rc_s, req.session_id, lp, ["scripted"]
            if "r1-r2" in suffix:
                _append_review_section(
                    "### Step R1\n- Checked: references\n- Result: no findings\n\n"
                    "### Step R2\n- Checked: executability\n- Result: no findings\n\n"
                )
                _write_log(lp, "R1 and R2 complete.")
            elif "-r3" in suffix:
                _append_review_section(
                    "### Step R3\n- Checked: security\n- Result: no findings\n\n"
                )
                _write_log(lp, "R3 complete.")
            elif "r4-r5" in suffix:
                _append_review_section(
                    "### Step R4\n- Checked: engineering\n- Result: no findings\n\n"
                    "### Step R5\n- Checked: personas\n- Result: no findings\n\n"
                )
                _write_log(lp, "R4 and R5 complete.")
            elif "r6" in suffix:
                r6_body = (
                    "### Step R6\n"
                    "- Checked: plan decomposition\n"
                    "- Split-Recommended: yes\n"
                    "- Proposed-Set: revnew\n"
                    "- Orchestrator-Scope: coordinate split slices\n"
                    "- Child-Plans:\n"
                    "  - Order 01: implement core slice\n\n"
                    if r6_recommends_split
                    else "### Step R6\n- Checked: plan decomposition\n- Split-Recommended: no\n\n"
                )
                r7_body = (
                    "### Step R7\n- Checked: cross-plan\n- Result: no findings\n\n"
                    if "r7" in suffix
                    else ""
                )
                _append_review_section(r6_body + r7_body)
                _write_log(lp, "R6 complete.")
            elif "s5-s6" in suffix:
                _append_review_section(
                    "### Step S5\n- Checked: open questions\n- Result: no findings\n\n"
                    "### Step S6\n- Checked: re-review check\n\n"
                    "### Findings\n"
                    "| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |\n"
                    "|---|---|---|---|---|---|---|---|---|\n"
                    "| F-01 | High | In-scope | R6 | plan scope | Plan is too broad; split into Set revnew | Low | REPLAN | Split into Set revnew |\n\n"
                    "### Decisions\n\nNone.\n\n"
                )
                _write_log(lp, "Done.\nAW-REVIEW: DONE")
            elif "s7" in suffix:
                ctx = artifact_meta.legacy_context(repo)
                artifact_meta.append(
                    plan_id6,
                    [
                        {
                            "op": "review",
                            "round": 1,
                            "review_kind": "gate",
                            "verdict": "REJECT - NEEDS REPLAN",
                            "readiness": "no-go",
                            "review_depth": "complex",
                            "observed_day": "2026-12-08",
                            "reviewer": "scripted",
                            "message": "R6 split recommended",
                        },
                        {
                            "op": "transition",
                            "from": "to-review",
                            "to": "reviewed",
                        },
                    ],
                    project_context=ctx,
                    actor={"tool": "scripted"},
                )
                _write_log(lp, "Finalized no-go.")
            else:
                _write_log(lp, "ok")
            return 0, req.session_id, lp, ["scripted"]

        effective_asker = split_coverage_asker
        if effective_asker is None:

            def _default_covered_asker(
                _state: Any,
                _prompt: str,
                *,
                original_part: str,
                host: str,
                repo: Any,
                runner: Any = None,
            ) -> tuple[str, str, tuple[str, ...]]:
                del original_part, host, repo, runner
                return ("covered", "SPLIT: PRESERVES ORIGINAL", ())

            effective_asker = _default_covered_asker

        events: list[dict[str, Any]] = []
        rc, sid, log_p, _argv = runner_shared.run_review_sequence(
            prompt_path,
            str(repo),
            None,
            plan_path,
            1,
            None,
            False,
            state=state,
            item=item,
            run_dir=run_dir,
            repo=repo,
            host_labels=host_labels,
            spawn_executor=_spawn_executor,
            save_state=lambda _rd, _st: None,
            append_jsonl=lambda _p, rec: events.append(dict(rec)),
            pal=runner_shared.Palette(False),
            attempt=attempt,
            spawn_followup=_spawn_followup,
            split_coverage_asker=effective_asker,
        )
        return {
            "rc": rc,
            "state": state,
            "item": item,
            "attempt": attempt,
            "events": events,
            "dispatched": dispatched_suffixes,
            "run_dir": run_dir,
        }

    def test_scripted_host_r6_nogo_triggers_split_allowlists_paths_and_does_not_enqueue(
        self,
    ) -> None:
        """Not tabulated: full scripted-host multi-step split workflow across oc and agy."""
        for host_name, host_labels in self._HOSTS:
            with tempfile.TemporaryDirectory(
                prefix=f"aw_split_host_{host_name}_"
            ) as td:
                repo = Path(td)
                _init_git_repo(repo)
                rb = RecordBuilder(repo)
                rb.release(
                    id6="rel001",
                    version="1.0.0",
                    status="planned",
                    summary="Next release",
                    when="2026-12-08",
                )
                rb.backlog(
                    id6="bkl001",
                    slug="split-item",
                    status="graduated",
                    blocks_release="next",
                    when="2026-12-08",
                )
                orig_path = _create_plan_record(
                    repo,
                    id6="orig01",
                    set_id="origset",
                    order=1,
                    slug="big-plan",
                    status="to-review",
                    from_backlog="bkl001",
                    blocks_release="next",
                )
                _create_plan_record(
                    repo,
                    id6="dep001",
                    set_id="downst",
                    order=1,
                    slug="dependent-plan",
                    status="to-review",
                    item_dependencies="executed:orig01",
                )
                _git_commit_all(repo, "seed repo for scripted host split")

                def _author_valid_set(work_root: Path, _req: Any) -> tuple[int, str]:
                    _build_valid_split_set(
                        work_root,
                        new_set_id="revnew",
                        orch_id6="norc01",
                        child_id6="nchl01",
                    )
                    return 0, "Authored complete Set revnew.\nAW-SPLIT-SET: revnew"

                res = self._run_scripted_review(
                    repo,
                    host_labels=host_labels,
                    plan_path=orig_path,
                    plan_id6="orig01",
                    initial_status="to-review",
                    split_handler=_author_valid_set,
                )

                self.assertEqual(res["rc"], 0, host_name)
                self.assertEqual(res["attempt"]["review_outcome"], "completed-negative")
                self.assertEqual(
                    res["attempt"].get("review_split_outcome"),
                    "completed",
                    f"{host_name}: {res['attempt']}",
                )
                self.assertTrue(
                    any(
                        e.get("event") == "review-split-completed"
                        and e.get("coverage_mapping")
                        == [["E-01", "covered", "nchl01", "E-01"]]
                        for e in res["events"]
                    ),
                    res["events"],
                )
                self.assertEqual(
                    res["attempt"].get("review_split_coverage_mapping"),
                    [["E-01", "covered", "nchl01", "E-01"]],
                )

                # Original plan retired with RETIRED banner.
                sup_path = (
                    repo / ".aw" / "records" / "plans" / "superseded" / orig_path.name
                )
                self.assertTrue(sup_path.is_file(), host_name)
                self.assertTrue(artifact_audit._has_retired_banner(sup_path))
                self.assertIn(
                    "split into Set revnew", sup_path.read_text(encoding="utf-8")
                )

                # Dependent plan rewritten to new orchestrator.
                ctx = artifact_meta.legacy_context(repo)
                dep_st = artifact_meta.read("dep001", project_context=ctx)
                self.assertEqual(
                    dep_st.fields.get("item_dependencies"), "executed:norc01"
                )

                # All split paths are accepted by classify_review_writes for review-lane commit.
                split_paths = res["attempt"].get("review_split_paths") or []
                self.assertGreaterEqual(len(split_paths), 6, split_paths)
                scope = runner_shared.classify_review_writes(
                    split_paths, id6="orig01", allowed_paths=split_paths
                )
                self.assertTrue(scope.clean, f"{host_name}: {scope}")
                self.assertEqual(scope.out_of_scope, ())

                # reconcile_disposition scores the completed split review cleanly (not fail-gate).
                disp, _out = runner_shared.reconcile_disposition(
                    repo, res["item"], res["run_dir"], 0, plan_repo=repo
                )
                self.assertEqual(disp, "reviewed", host_name)

                # New plans reported in next_actions and formatted report, never enqueued in state["queue"].
                next_acts = res["attempt"].get("next_actions") or []
                next_ids = [a["id6"] for a in next_acts]
                self.assertEqual(next_ids, ["norc01", "nchl01"])
                self.assertEqual(
                    [q["id6"] for q in res["state"]["queue"]],
                    ["orig01"],
                    "newly split plans must NEVER be appended to state['queue'] (76hik-sih74 2.6)",
                )
                report_lines = runner_shared.format_generated_next_actions_section(
                    res["state"], host_command=host_labels.command
                )
                report_text = "\n".join(report_lines)
                self.assertIn("norc01", report_text)
                self.assertIn("nchl01", report_text)

    def test_scripted_host_refuses_split_for_pre_approved_plan_after_demotion(
        self,
    ) -> None:
        """Not tabulated: verifies AC-12 refusal when an approved plan was demoted before Prompt 1."""
        with tempfile.TemporaryDirectory(prefix="aw_split_refuse_app_") as td:
            repo = Path(td)
            _init_git_repo(repo)
            orig_path = _create_plan_record(
                repo,
                id6="orig02",
                set_id="origset",
                order=1,
                slug="big-plan",
                status="to-review",  # demoted before Prompt 1
            )
            _git_commit_all(repo, "seed demoted approved plan")

            split_called = {"called": False}

            def _should_not_run(_work: Path, _req: Any) -> tuple[int, str]:
                split_called["called"] = True
                return 0, "AW-SPLIT-SET: badset"

            res = self._run_scripted_review(
                repo,
                host_labels=runner_shared.OC_HOST_LABELS,
                plan_path=orig_path,
                plan_id6="orig02",
                initial_status="approved",  # captured before runner demotion
                split_handler=_should_not_run,
            )

            self.assertFalse(split_called["called"])
            self.assertEqual(res["attempt"].get("review_split_outcome"), "refused")
            refusal_events = [
                e for e in res["events"] if e.get("event") == "review-split-refused"
            ]
            self.assertEqual(len(refusal_events), 1)
            self.assertEqual(refusal_events[0]["code"], "split-refused-approved")
            self.assertTrue(orig_path.is_file())

    def test_scripted_host_refuses_split_for_split_born_plan(self) -> None:
        """Not tabulated: verifies Section 10 item 7 bound refusing recursive split."""
        with tempfile.TemporaryDirectory(prefix="aw_split_refuse_recur_") as td:
            repo = Path(td)
            _init_git_repo(repo)
            orig_path = _create_plan_record(
                repo,
                id6="orig03",
                set_id="origset",
                order=1,
                slug="big-plan",
                status="to-review",
                split_from="anc001",
            )
            _git_commit_all(repo, "seed split-born plan")

            split_called = {"called": False}

            def _should_not_run(_work: Path, _req: Any) -> tuple[int, str]:
                split_called["called"] = True
                return 0, "AW-SPLIT-SET: badset"

            res = self._run_scripted_review(
                repo,
                host_labels=runner_shared.AGY_HOST_LABELS,
                plan_path=orig_path,
                plan_id6="orig03",
                initial_status="to-review",
                split_handler=_should_not_run,
            )

            self.assertFalse(split_called["called"])
            self.assertEqual(res["attempt"].get("review_split_outcome"), "refused")
            refusal_events = [
                e for e in res["events"] if e.get("event") == "review-split-refused"
            ]
            self.assertEqual(len(refusal_events), 1)
            self.assertEqual(refusal_events[0]["code"], "split-refused-already-split")
            self.assertTrue(orig_path.is_file())

    def test_scripted_host_rolls_back_on_authoring_failure(self) -> None:
        """Not tabulated: verifies AC-12 rollback when split authoring produces invalid Set."""
        with tempfile.TemporaryDirectory(prefix="aw_split_author_fail_") as td:
            repo = Path(td)
            _init_git_repo(repo)
            orig_path = _create_plan_record(
                repo,
                id6="orig04",
                set_id="origset",
                order=1,
                slug="big-plan",
                status="to-review",
            )
            _git_commit_all(repo, "seed plan for authoring failure")

            created_paths: list[Path] = []

            def _author_broken_set(work_root: Path, _req: Any) -> tuple[int, str]:
                # Author an invalid Set (draft status + TODO placeholder + no coverage).
                orch, ch = _build_valid_split_set(
                    work_root,
                    new_set_id="revbad",
                    orch_id6="borc01",
                    child_id6="bchl01",
                    child_status="draft",
                    child_body=_conforming_child_body(todo_placeholder=True),
                    coverage_verdict=None,
                )
                created_paths.extend([orch, ch])
                return 0, "AW-SPLIT-SET: revbad"

            res = self._run_scripted_review(
                repo,
                host_labels=runner_shared.OC_HOST_LABELS,
                plan_path=orig_path,
                plan_id6="orig04",
                initial_status="to-review",
                split_handler=_author_broken_set,
            )

            self.assertEqual(res["attempt"].get("review_split_outcome"), "failed")
            fail_events = [
                e for e in res["events"] if e.get("event") == "review-split-failed"
            ]
            self.assertEqual(len(fail_events), 1)
            self.assertTrue(fail_events[0]["errors"])

            # Every partial file and meta log created by the failed authoring turn is deleted.
            meta_dir = repo / ".aw" / "records" / "meta"
            for p in created_paths:
                self.assertFalse(p.exists(), f"orphan plan file survived rollback: {p}")
            self.assertFalse((meta_dir / "borc01.jsonl").exists())
            self.assertFalse((meta_dir / "bchl01.jsonl").exists())

            # Original plan remains untouched in pending/ at reviewed + no-go.
            self.assertTrue(orig_path.is_file())
            ctx = artifact_meta.legacy_context(repo)
            st = artifact_meta.read("orig04", project_context=ctx)
            self.assertEqual(st.status, "reviewed")
            self.assertEqual(st.fields.get("readiness"), "no-go")

    def test_scripted_host_refuses_split_when_coverage_map_omits_obligation(
        self,
    ) -> None:
        """Scripted host refuses split on both oc and agy when map omits original E-01."""
        for host_name, host_labels in self._HOSTS:
            with tempfile.TemporaryDirectory(
                prefix=f"aw_split_omit_{host_name}_"
            ) as td:
                repo = Path(td)
                _init_git_repo(repo)
                rb = RecordBuilder(repo)
                rb.release(
                    id6="rel001",
                    version="1.0.0",
                    status="planned",
                    summary="Next release",
                    when="2026-12-08",
                )
                rb.backlog(
                    id6="bkl001",
                    slug="split-item",
                    status="graduated",
                    blocks_release="next",
                    when="2026-12-08",
                )
                orig_path = _create_plan_record(
                    repo,
                    id6="orig05",
                    set_id="origset",
                    order=1,
                    slug="big-plan",
                    status="to-review",
                    from_backlog="bkl001",
                    blocks_release="next",
                )
                _git_commit_all(repo, "seed repo for omitted-obligation split test")

                created_paths: list[Path] = []

                def _author_omitting_set(work_root: Path, _req: Any) -> tuple[int, str]:
                    orch, ch = _build_valid_split_set(
                        work_root,
                        new_set_id="revnew",
                        orch_id6="norc05",
                        child_id6="nchl05",
                        split_coverage_rows=[],
                    )
                    created_paths.extend([orch, ch])
                    return 0, "Authored Set with empty map.\nAW-SPLIT-SET: revnew"

                res = self._run_scripted_review(
                    repo,
                    host_labels=host_labels,
                    plan_path=orig_path,
                    plan_id6="orig05",
                    initial_status="to-review",
                    split_handler=_author_omitting_set,
                )

                self.assertEqual(
                    res["attempt"].get("review_split_outcome"), "failed", host_name
                )
                fail_events = [
                    e for e in res["events"] if e.get("event") == "review-split-failed"
                ]
                self.assertEqual(len(fail_events), 1, host_name)
                self.assertIn("coverage_mapping", fail_events[0], host_name)
                self.assertEqual(fail_events[0]["coverage_mapping"], [], host_name)
                self.assertTrue(
                    any("split coverage:" in err for err in fail_events[0]["errors"]),
                    f"{host_name}: {fail_events[0]}",
                )

                self.assertTrue(orig_path.is_file(), host_name)
                ctx = artifact_meta.legacy_context(repo)
                artifact_meta.drop_scan_freshness()
                st = artifact_meta.read("orig05", project_context=ctx)
                self.assertEqual(st.fields.get("from_backlog"), "bkl001", host_name)
                self.assertEqual(st.fields.get("blocks_release"), "next", host_name)

                meta_dir = repo / ".aw" / "records" / "meta"
                for p in created_paths:
                    self.assertFalse(p.exists(), f"{host_name}: orphan {p}")
                self.assertFalse((meta_dir / "norc05.jsonl").exists(), host_name)
                self.assertFalse((meta_dir / "nchl05.jsonl").exists(), host_name)

    def test_scripted_host_refuses_split_when_authoring_edits_original_plan(
        self,
    ) -> None:
        """Scripted host refuses split on both oc and agy when authoring edits original plan."""
        for host_name, host_labels in self._HOSTS:
            with tempfile.TemporaryDirectory(
                prefix=f"aw_split_edit_plan_{host_name}_"
            ) as td:
                repo = Path(td)
                _init_git_repo(repo)
                orig_path = _create_plan_record(
                    repo,
                    id6="orig06",
                    set_id="origset",
                    order=1,
                    slug="big-plan",
                    status="to-review",
                )
                _git_commit_all(repo, "seed repo for original-plan edit test")

                created_paths: list[Path] = []
                plan_before_split: dict[str, bytes] = {}

                def _author_and_edit_original(
                    work_root: Path, _req: Any
                ) -> tuple[int, str]:
                    orch, ch = _build_valid_split_set(
                        work_root,
                        new_set_id="revnew",
                        orch_id6="norc06",
                        child_id6="nchl06",
                    )
                    created_paths.extend([orch, ch])
                    target_orig = work_root / orig_path.relative_to(repo)
                    plan_before_split["bytes"] = target_orig.read_bytes()
                    target_orig.write_text(
                        target_orig.read_text(encoding="utf-8")
                        + "\n<!-- tampered -->\n",
                        encoding="utf-8",
                    )
                    return 0, "AW-SPLIT-SET: revnew"

                res = self._run_scripted_review(
                    repo,
                    host_labels=host_labels,
                    plan_path=orig_path,
                    plan_id6="orig06",
                    initial_status="to-review",
                    split_handler=_author_and_edit_original,
                )

                self.assertEqual(
                    res["attempt"].get("review_split_outcome"), "failed", host_name
                )
                self.assertEqual(
                    res["attempt"].get("review_split_error"),
                    "split authoring modified the original plan",
                    host_name,
                )
                fail_events = [
                    e for e in res["events"] if e.get("event") == "review-split-failed"
                ]
                self.assertEqual(len(fail_events), 1, host_name)
                self.assertEqual(
                    fail_events[0]["reason"],
                    "split authoring modified the original plan",
                    host_name,
                )
                self.assertEqual(
                    orig_path.read_bytes(), plan_before_split["bytes"], host_name
                )
                meta_dir = repo / ".aw" / "records" / "meta"
                for p in created_paths:
                    self.assertFalse(p.exists(), f"{host_name}: orphan {p}")
                self.assertFalse((meta_dir / "norc06.jsonl").exists(), host_name)
                self.assertFalse((meta_dir / "nchl06.jsonl").exists(), host_name)

    def test_scripted_host_refuses_split_when_authoring_edits_original_meta_log(
        self,
    ) -> None:
        """Scripted host refuses split on both oc and agy when authoring edits original meta log."""
        for host_name, host_labels in self._HOSTS:
            with tempfile.TemporaryDirectory(
                prefix=f"aw_split_edit_meta_{host_name}_"
            ) as td:
                repo = Path(td)
                _init_git_repo(repo)
                orig_path = _create_plan_record(
                    repo,
                    id6="orig07",
                    set_id="origset",
                    order=1,
                    slug="big-plan",
                    status="to-review",
                )
                _git_commit_all(repo, "seed repo for original-meta-log edit test")

                created_paths: list[Path] = []
                meta_before_split: dict[str, bytes] = {}

                def _author_and_edit_meta(
                    work_root: Path, _req: Any
                ) -> tuple[int, str]:
                    orch, ch = _build_valid_split_set(
                        work_root,
                        new_set_id="revnew",
                        orch_id6="norc07",
                        child_id6="nchl07",
                    )
                    created_paths.extend([orch, ch])
                    orig_meta_path = (
                        work_root / ".aw" / "records" / "meta" / "orig07.jsonl"
                    )
                    meta_before_split["bytes"] = orig_meta_path.read_bytes()
                    ctx = artifact_meta.legacy_context(work_root)
                    res_app = artifact_meta.append(
                        "orig07",
                        [{"op": "note", "message": "tamper metadata log during split"}],
                        project_context=ctx,
                        actor={"tool": "test-tamper"},
                    )
                    assert res_app.get("committed"), res_app
                    return 0, "AW-SPLIT-SET: revnew"

                res = self._run_scripted_review(
                    repo,
                    host_labels=host_labels,
                    plan_path=orig_path,
                    plan_id6="orig07",
                    initial_status="to-review",
                    split_handler=_author_and_edit_meta,
                )

                self.assertEqual(
                    res["attempt"].get("review_split_outcome"), "failed", host_name
                )
                self.assertEqual(
                    res["attempt"].get("review_split_error"),
                    "split authoring modified the original plan's metadata log",
                    host_name,
                )
                fail_events = [
                    e for e in res["events"] if e.get("event") == "review-split-failed"
                ]
                self.assertEqual(len(fail_events), 1, host_name)
                self.assertEqual(
                    fail_events[0]["reason"],
                    "split authoring modified the original plan's metadata log",
                    host_name,
                )
                orig_meta_path = repo / ".aw" / "records" / "meta" / "orig07.jsonl"
                self.assertEqual(
                    orig_meta_path.read_bytes(),
                    meta_before_split["bytes"],
                    host_name,
                )
                meta_dir = repo / ".aw" / "records" / "meta"
                for p in created_paths:
                    self.assertFalse(p.exists(), f"{host_name}: orphan {p}")
                self.assertFalse((meta_dir / "norc07.jsonl").exists(), host_name)
                self.assertFalse((meta_dir / "nchl07.jsonl").exists(), host_name)

    def _assert_scripted_host_split_judge_case(
        self,
        *,
        answer: str,
        detail: str,
        quotes: tuple[str, ...],
    ) -> None:
        """Run one split-coverage judge outcome across both oc and agy scripted hosts."""
        for host_name, host_labels in self._HOSTS:
            with tempfile.TemporaryDirectory(
                prefix=f"aw_split_judge_{host_name}_{answer}_"
            ) as td:
                repo = Path(td)
                _init_git_repo(repo)
                rb = RecordBuilder(repo)
                rb.release(
                    id6="rel001",
                    version="1.0.0",
                    status="planned",
                    summary="Next release",
                    when="2026-12-08",
                )
                rb.backlog(
                    id6="bkl001",
                    slug="split-item",
                    status="graduated",
                    blocks_release="next",
                    when="2026-12-08",
                )
                rb.spec(
                    id6="spc001",
                    slug="split-spec",
                    status="approved",
                    when="2026-12-08",
                )
                _create_plan_record(
                    repo,
                    id6="preq01",
                    set_id="prereq",
                    order=1,
                    slug="prereq",
                    status="to-review",
                )
                orig_path = _create_plan_record(
                    repo,
                    id6="orig08",
                    set_id="origset",
                    order=1,
                    slug="big-plan",
                    status="to-review",
                    from_backlog="bkl001",
                    from_spec="spc001",
                    blocks_release="next",
                    item_dependencies="executed:preq01",
                )
                _create_plan_record(
                    repo,
                    id6="dep001",
                    set_id="downst",
                    order=1,
                    slug="dependent-plan",
                    status="to-review",
                    item_dependencies="executed:orig08",
                )
                _git_commit_all(repo, "seed repo for judge outcome test")

                created_paths: list[Path] = []
                pre_split_digest: dict[str, str] = {}

                def _author_valid_set(work_root: Path, _req: Any) -> tuple[int, str]:
                    target_orig = work_root / orig_path.relative_to(repo)
                    pre_split_digest["full"] = split_coverage.original_digest(
                        target_orig.read_text(encoding="utf-8")
                    )
                    orch, ch = _build_valid_split_set(
                        work_root,
                        new_set_id="revnew",
                        orch_id6="norc08",
                        child_id6="nchl08",
                        child_deps="executed:preq01",
                    )
                    created_paths.extend([orch, ch])
                    return 0, "Authored complete Set revnew.\nAW-SPLIT-SET: revnew"

                def _stub_asker(
                    _state: Any,
                    _prompt: str,
                    *,
                    original_part: str,
                    host: str,
                    repo: Any,
                    runner: Any = None,
                    _ans: str = answer,
                    _det: str = detail,
                    _q: tuple[str, ...] = quotes,
                ) -> tuple[str, str, tuple[str, ...]]:
                    del original_part, host, repo, runner
                    return (_ans, _det, _q)

                res = self._run_scripted_review(
                    repo,
                    host_labels=host_labels,
                    plan_path=orig_path,
                    plan_id6="orig08",
                    initial_status="to-review",
                    split_handler=_author_valid_set,
                    split_coverage_asker=_stub_asker,
                )

                label = f"{host_name}/{answer}"
                self.assertEqual(res["rc"], 0, label)

                judged_events = [
                    e
                    for e in res["events"]
                    if e.get("event") == "review-split-coverage-judged"
                ]
                self.assertEqual(len(judged_events), 1, label)
                self.assertEqual(judged_events[0]["answer"], answer, label)
                self.assertEqual(
                    judged_events[0]["original_digest"],
                    pre_split_digest["full"],
                    label,
                )
                self.assertEqual(
                    judged_events[0]["mapping"],
                    [["E-01", "covered", "nchl08", "E-01"]],
                    label,
                )
                self.assertEqual(
                    res["attempt"]["review_split_coverage"]["answer"],
                    answer,
                    label,
                )

                ctx = artifact_meta.legacy_context(repo)
                artifact_meta.drop_scan_freshness()
                meta_dir = repo / ".aw" / "records" / "meta"

                if answer == "covered":
                    self.assertEqual(
                        res["attempt"].get("review_split_outcome"),
                        "completed",
                        label,
                    )
                    sup_path = (
                        repo
                        / ".aw"
                        / "records"
                        / "plans"
                        / "superseded"
                        / orig_path.name
                    )
                    self.assertTrue(sup_path.is_file(), label)
                    self.assertFalse(orig_path.exists(), label)

                    for nid in ("norc08", "nchl08"):
                        nst = artifact_meta.read(nid, project_context=ctx)
                        self.assertEqual(
                            nst.fields.get("from_backlog"), "bkl001", label
                        )
                        self.assertEqual(nst.fields.get("from_spec"), "spc001", label)
                        self.assertEqual(
                            nst.fields.get("blocks_release"), "next", label
                        )

                    dep_st = artifact_meta.read("dep001", project_context=ctx)
                    self.assertEqual(
                        dep_st.fields.get("item_dependencies"),
                        "executed:norc08",
                        label,
                    )

                    # Durable coverage note recorded in new orchestrator's metadata log.
                    orch_events = [
                        artifact_meta.decode_line(ln)
                        for ln in (meta_dir / "norc08.jsonl")
                        .read_text(encoding="utf-8")
                        .splitlines(keepends=True)
                        if ln.strip()
                    ]
                    expected_note = (
                        f"split coverage of orig08: covered by {host_name} judge; "
                        f"obligation map in ## Split coverage; "
                        f"original digest {pre_split_digest['full'][:12]}"
                    )
                    note_msgs = [
                        ev.get("message")
                        for ev in orch_events
                        if ev.get("op") == "note"
                    ]
                    self.assertIn(expected_note, note_msgs, label)
                    print(f"[{label}] orchestrator coverage note: {expected_note}")
                else:
                    self.assertEqual(
                        res["attempt"].get("review_split_outcome"),
                        "failed",
                        label,
                    )
                    fail_events = [
                        e
                        for e in res["events"]
                        if e.get("event") == "review-split-failed"
                    ]
                    self.assertEqual(len(fail_events), 1, label)
                    self.assertEqual(
                        fail_events[0]["coverage_mapping"],
                        [["E-01", "covered", "nchl08", "E-01"]],
                        label,
                    )
                    if answer == "uncovered":
                        self.assertEqual(fail_events[0]["errors"], list(quotes), label)

                    # Original preserved in pending/ with provenance, release gate, and deps intact.
                    self.assertTrue(orig_path.is_file(), label)
                    orig_st = artifact_meta.read("orig08", project_context=ctx)
                    self.assertEqual(
                        orig_st.fields.get("from_backlog"), "bkl001", label
                    )
                    self.assertEqual(orig_st.fields.get("from_spec"), "spc001", label)
                    self.assertEqual(
                        orig_st.fields.get("blocks_release"), "next", label
                    )
                    self.assertEqual(
                        orig_st.fields.get("item_dependencies"),
                        "executed:preq01",
                        label,
                    )

                    # Dependent still names original.
                    dep_st = artifact_meta.read("dep001", project_context=ctx)
                    self.assertEqual(
                        dep_st.fields.get("item_dependencies"),
                        "executed:orig08",
                        label,
                    )

                    # No new plan files or metadata logs survived rollback.
                    for p in created_paths:
                        self.assertFalse(p.exists(), f"{label}: orphan {p}")
                    self.assertFalse((meta_dir / "norc08.jsonl").exists(), label)
                    self.assertFalse((meta_dir / "nchl08.jsonl").exists(), label)

    def test_scripted_host_split_coverage_judge_covered_across_oc_and_agy(
        self,
    ) -> None:
        self._assert_scripted_host_split_judge_case(
            answer="covered",
            detail="SPLIT: PRESERVES ORIGINAL",
            quotes=(),
        )

    def test_scripted_host_split_coverage_judge_uncovered_across_oc_and_agy(
        self,
    ) -> None:
        self._assert_scripted_host_split_judge_case(
            answer="uncovered",
            detail="SPLIT: DROPS OBLIGATIONS\nQUOTE: Implement the planned change.",
            quotes=("Implement the planned change.",),
        )

    def test_scripted_host_split_coverage_judge_unknown_across_oc_and_agy(
        self,
    ) -> None:
        self._assert_scripted_host_split_judge_case(
            answer="unknown",
            detail="Unstructured reply without sentinel",
            quotes=(),
        )

    def test_scripted_host_split_coverage_judge_could_not_ask_across_oc_and_agy(
        self,
    ) -> None:
        self._assert_scripted_host_split_judge_case(
            answer="could-not-ask",
            detail="judge timed out after 180s",
            quotes=(),
        )


class StrictSplitDispatchAuthorizationTests(unittest.TestCase):
    """Phase 1B: strict dispatch authorization separated from legacy historical parsing."""

    _GATE_REJECT = {
        "op": "review",
        "round": 1,
        "review_kind": "gate",
        "verdict": "REJECT - NEEDS REPLAN",
        "readiness": "no-go",
    }

    _VALID_ROUND = (
        "## Round 1\n\n"
        "### Step R6\n"
        "- Checked: plan decomposition\n"
        "- Split-Recommended: yes\n"
        "- Proposed-Set: revnew\n"
        "- Orchestrator-Scope: coordinate replacement slices\n"
        "- Child-Plans:\n"
        "  - 01 Implement core logic.\n\n"
        "### Findings\n"
        "| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |\n"
        "|---|---|---|---|---|---|---|---|---|\n"
        "| PR-001 | HIGH | IN-SCOPE | R6 decomposition | E-01 | Split into Set revnew | Low | REPLAN | Replace with revnew |\n"
    )

    def test_valid_explicit_authorization_passes(self) -> None:
        auth = review_split.authorize_post_review_split(
            self._VALID_ROUND, gate_event=self._GATE_REJECT
        )
        self.assertTrue(auth.authorized)
        self.assertIsNone(auth.code)
        self.assertEqual(auth.recommendation.proposed_set_id, "revnew")
        self.assertEqual(len(auth.recommendation.child_boundaries), 1)

    def test_refuses_prose_and_findings_fallback_while_legacy_parser_keeps_reading(
        self,
    ) -> None:
        cases = (
            (
                "no-r6-section",
                (
                    "## Round 1\n\n"
                    "### Findings\n"
                    "| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |\n"
                    "|---|---|---|---|---|---|---|---|---|\n"
                    "| PR-001 | HIGH | IN-SCOPE | R6 | E-01 | Considered split into two plans | Low | FIXED | Fixed in place |\n"
                ),
                review_split.AUTH_NO_R6,
                True,
            ),
            (
                "r6-checked-only",
                (
                    "## Round 1\n\n"
                    "### Step R6\n"
                    "- Checked: plan decomposition\n\n"
                    "### Findings\n"
                    "| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |\n"
                    "|---|---|---|---|---|---|---|---|---|\n"
                    "| PR-001 | HIGH | IN-SCOPE | R6 | E-01 | Considered split | Low | REPLAN | Replan |\n"
                ),
                review_split.AUTH_DECISION_MISSING,
                True,
            ),
            (
                "shorthand-aw-split-only",
                (
                    "## Round 1\n\n"
                    "### Step R6\n"
                    "- Checked: decomposition\n"
                    "AW-SPLIT: splitset\n"
                ),
                review_split.AUTH_DECISION_MISSING,
                True,
            ),
            (
                "proposed-set-only",
                (
                    "## Round 1\n\n"
                    "### Step R6\n"
                    "- Checked: decomposition\n"
                    "- Proposed-Set: subsys\n"
                ),
                review_split.AUTH_DECISION_MISSING,
                True,
            ),
            (
                "malformed-e-items-only",
                (
                    "## Round 1\n\n"
                    "### Step R6\n"
                    "- Checked: decomposition\n"
                    "- Split-Recommended: e-items-only\n\n"
                    "### Findings\n"
                    "| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |\n"
                    "|---|---|---|---|---|---|---|---|---|\n"
                    "| PR-001 | HIGH | IN-SCOPE | R6 | E-01 | Split items | Low | FIXED | Split in place |\n"
                ),
                review_split.AUTH_DECISION_CONFLICT,
                True,
            ),
            (
                "older-yes-newer-findings-only",
                (
                    self._VALID_ROUND + "\n## Round 2\n\n### Findings\n"
                    "| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |\n"
                    "|---|---|---|---|---|---|---|---|---|\n"
                    "| PR-001 | HIGH | IN-SCOPE | R6 | E-01 | Split note | Low | FIXED | Resolved |\n"
                ),
                review_split.AUTH_NO_R6,
                True,
            ),
        )
        for label, text, expected_code, legacy_pos in cases:
            with self.subTest(case=label):
                legacy = review_split.extract_r6_split_recommendation(text)
                self.assertEqual(legacy.recommended, legacy_pos)
                auth = review_split.authorize_post_review_split(
                    text, gate_event=self._GATE_REJECT
                )
                self.assertFalse(auth.authorized)
                self.assertEqual(auth.code, expected_code)

    def test_explicit_no_declines_even_with_findings_row_mentioning_split(self) -> None:
        text = (
            "## Round 1\n\n"
            "### Step R6\n"
            "- Checked: decomposition\n"
            "- Split-Recommended: no\n\n"
            "### Findings\n"
            "| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |\n"
            "|---|---|---|---|---|---|---|---|---|\n"
            "| PR-001 | HIGH | IN-SCOPE | R6 | E-01 | Split considered and declined | Low | REPLAN | Different issue |\n"
        )
        auth = review_split.authorize_post_review_split(
            text, gate_event=self._GATE_REJECT
        )
        self.assertFalse(auth.authorized)
        self.assertEqual(auth.code, review_split.AUTH_DECLINED)

    def test_conflicting_duplicate_lines_and_duplicate_r6_refused(self) -> None:
        dup_lines = self._VALID_ROUND.replace(
            "- Split-Recommended: yes\n",
            "- Split-Recommended: yes\n- Split-Recommended: no\n",
        )
        auth_lines = review_split.authorize_post_review_split(
            dup_lines, gate_event=self._GATE_REJECT
        )
        self.assertFalse(auth_lines.authorized)
        self.assertEqual(auth_lines.code, review_split.AUTH_DECISION_CONFLICT)

        dup_r6 = (
            self._VALID_ROUND
            + "\n### Step R6\n- Checked: duplicate\n- Split-Recommended: no\n"
        )
        auth_r6 = review_split.authorize_post_review_split(
            dup_r6, gate_event=self._GATE_REJECT
        )
        self.assertFalse(auth_r6.authorized)
        self.assertEqual(auth_r6.code, review_split.AUTH_DECISION_CONFLICT)

    def test_incomplete_breakdown_refused(self) -> None:
        no_children = (
            "## Round 1\n\n### Step R6\n"
            "- Checked: decomposition\n"
            "- Split-Recommended: yes\n"
            "- Proposed-Set: revnew\n"
            "- Orchestrator-Scope: coordinate\n"
        )
        auth = review_split.authorize_post_review_split(
            no_children, gate_event=self._GATE_REJECT
        )
        self.assertFalse(auth.authorized)
        self.assertEqual(auth.code, review_split.AUTH_INCOMPLETE_BREAKDOWN)

    def test_unrelated_or_negated_replan_finding_refused(self) -> None:
        for area, text in (
            ("Security", "Unrelated credential bug"),
            ("R6.3 spec", "Spec R6.3 distinction between wiring and implementation"),
            ("R6 decomposition", "No child-plan split is needed"),
        ):
            with self.subTest(area=area):
                review = self._VALID_ROUND.replace(
                    "| PR-001 | HIGH | IN-SCOPE | R6 decomposition | E-01 | Split into Set revnew | Low | REPLAN | Replace with revnew |",
                    f"| PR-001 | HIGH | IN-SCOPE | {area} | E-01 | {text} | Low | REPLAN | Wait |",
                )
                auth = review_split.authorize_post_review_split(
                    review, gate_event=self._GATE_REJECT
                )
                self.assertFalse(auth.authorized)
                self.assertEqual(auth.code, review_split.AUTH_NO_SPLIT_FINDING)

    def test_verdict_round_and_kind_mismatches_refused(self) -> None:
        for label, ev in (
            ("missing", None),
            (
                "approve",
                {
                    "op": "review",
                    "round": 1,
                    "review_kind": "gate",
                    "verdict": "APPROVE WITH REVISIONS APPLIED",
                    "readiness": "go-pending-approval",
                },
            ),
            (
                "wrong-round",
                {**self._GATE_REJECT, "round": 2},
            ),
            (
                "refinement",
                {**self._GATE_REJECT, "review_kind": "refinement"},
            ),
        ):
            with self.subTest(case=label):
                auth = review_split.authorize_post_review_split(
                    self._VALID_ROUND, gate_event=ev
                )
                self.assertFalse(auth.authorized)
                self.assertEqual(auth.code, review_split.AUTH_VERDICT_MISMATCH)

    def test_runner_refuses_prose_only_split_without_spawning_authoring_turn(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            _init_git_repo(repo)
            run_dir = repo / ".aw" / "records" / "runs" / "run-p1b"
            (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
            plan_path = _create_plan_record(
                repo,
                id6="origp1",
                set_id="p1bset",
                order=1,
                slug="prose-only",
                status="to-review",
            )
            _git_commit_all(repo, "seed prose-only plan")
            ctx = artifact_meta.legacy_context(repo)
            artifact_meta.append(
                "origp1",
                [
                    {
                        "op": "review",
                        "round": 1,
                        "review_kind": "gate",
                        "verdict": "REJECT - NEEDS REPLAN",
                        "readiness": "no-go",
                        "review_depth": "complex",
                        "observed_day": "2026-12-31",
                        "reviewer": "scripted",
                    }
                ],
                project_context=ctx,
                actor={"tool": "scripted"},
            )
            prose_review = (
                "## Round 1\n\n"
                "### Findings\n"
                "| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |\n"
                "|---|---|---|---|---|---|---|---|---|\n"
                "| PR-001 | HIGH | IN-SCOPE | R6 | E-01 | Considered split | Low | REPLAN | Unrelated |\n"
            )
            dispatched: list[str] = []
            events: list[dict[str, Any]] = []
            state: dict[str, Any] = {"run_id": "run-p1b", "queue": []}
            item: dict[str, Any] = {"id6": "origp1", "initial_status": "to-review"}
            attempt: dict[str, Any] = {}
            orig_state = artifact_meta.read("origp1", project_context=ctx)
            runner_shared._run_post_review_split(
                target_root=repo,
                plan_file=plan_path,
                plan_rel=plan_path.relative_to(repo).as_posix(),
                state=state,
                item=item,
                attempt=attempt,
                run_dir=run_dir,
                attempt_no=1,
                session_id="sess-1",
                review_text=prose_review,
                state_initial=orig_state,
                host_labels=runner_shared.OC_HOST_LABELS,
                save_state=lambda rd, st: None,
                append_jsonl=lambda p, row: events.append(dict(row)),
                dispatch_step=lambda *a, **k: (
                    dispatched.append("split"),
                    0,
                    None,
                    run_dir / "sessions" / "never.jsonl",
                    [],
                )[1:],
                get_reply_text=lambda p: "",
                step_count=1,
                lane_notice=None,
            )
            self.assertEqual(dispatched, [])
            self.assertEqual(attempt.get("review_split_outcome"), "refused")
            self.assertEqual(
                (attempt.get("review_split_refusal") or {}).get("code"),
                review_split.AUTH_NO_R6,
            )
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0].get("event"), "review-split-refused")
            self.assertEqual(events[0].get("code"), review_split.AUTH_NO_R6)
            self.assertTrue(plan_path.exists())


if __name__ == "__main__":
    unittest.main()

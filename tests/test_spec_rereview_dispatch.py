"""Behavioral tests for spec review and re-review dispatch (spec 76hik-sih74 3.3).

Verifies:
- Explicitly selecting a ``reviewed`` spec with ``--action review`` (e.g. ``aw agy review <id>``)
  is admitted without requiring ``--yes`` or demoting the spec, sets ``action="review"``,
  ``review_handler="spec-review"``, ``rereview=True``, ``status="queued"``, and captures
  ``rereview_baseline_review_count``.
- Selecting a ``to-review`` spec with ``--action review`` succeeds across hosts.
- ``reconcile_disposition`` for a re-reviewed spec fails closed (``rereview-no-fresh-review``)
  when no new gate review event was appended, and returns ``reviewed`` once a new gate review
  event is recorded alongside a conforming ``.review.md`` file.
- ``execute_item_core`` does not run IPD re-review demotion on a ``reviewed`` spec.
- ``enforce_requested_action("review", ...)`` reports accurate, type-aware wording for non-IPD
  items (never claiming a spec executes or orchestrates) and names ``aw specs set to-review``
  and ``--type spec``.
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_meta, review_findings, runner_shared
from agent_workflows.runners import (
    agy as agy_runipd,
    codex as codex_runipd,
    kiro as kiro_runipd,
    oc as oc_runipd,
)
from tests.record_builder import RecordBuilder

_HOSTS = (
    ("oc", oc_runipd),
    ("agy", agy_runipd),
    ("kiro", kiro_runipd),
    ("codex", codex_runipd),
)


def _init_repo(path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=path, check=True
    )
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=path, check=True)
    cfg = path / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
    )
    (path / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    return path


def _write_gate_review_record(
    repo: Path, *, subject_id: str, round_no: int, setid: str = "specset"
) -> Path:
    rev_dir = repo / ".aw" / "records" / "reviews"
    rev_dir.mkdir(parents=True, exist_ok=True)
    rev_path = (
        rev_dir / f"20261226-{setid}-{round_no:02d}-{subject_id}-review.review.md"
    )
    body = review_findings.render_review(
        subject_id=subject_id,
        subject_type="spec",
        reviewed_at="2026-12-26",
        reviewer="test/reviewer",
        verdict="APPROVE",
        rounds=[
            review_findings.Round(
                number=round_no,
                findings=(),
                decisions=(),
            )
        ],
    )
    rev_path.write_text(body, encoding="utf-8")
    return rev_path


def _append_gate_review_event(repo: Path, *, id6: str, round_no: int) -> None:
    ctx = artifact_meta.legacy_context(repo)
    artifact_meta.append(
        id6,
        [
            {
                "op": "review",
                "review_kind": "gate",
                "round": round_no,
                "verdict": "APPROVE",
                "reviewer": "test/reviewer",
                "findings_summary": "0 findings",
            }
        ],
        dry_run=False,
        actor={"tool": "aw meta log-review"},
        project_context=ctx,
    )


def _make_spec(
    repo: Path,
    *,
    id6: str,
    status: str,
    setid: str = "specset",
    order: int = 1,
    with_round_one_review: bool = False,
) -> Path:
    rb = RecordBuilder(repo)
    history: list[str] = []
    if status in ("reviewed", "approved", "implementing"):
        history.append("- 2026-12-26 reviewed (test): APPROVE")
    history.append("- 2026-12-26 to-review (test): authored")
    spec_path = Path(
        rb.spec(
            id6=id6,
            title=f"Spec {id6}",
            set=setid,
            order=order,
            status=status,
            summary="Test specification for review dispatch.",
            history=history,
        )
    )
    if with_round_one_review:
        _write_gate_review_record(repo, subject_id=id6, round_no=1, setid=setid)
        _append_gate_review_event(repo, id6=id6, round_no=1)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", f"add spec {id6}"], cwd=repo, check=True)
    return spec_path


class TestSpecReviewAndRereviewDispatch(unittest.TestCase):
    def test_reviewed_spec_admitted_for_rereview_without_yes_all_hosts(self) -> None:
        for host_name, mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = _init_repo(Path(td))
                    spec_path = _make_spec(
                        repo,
                        id6="sprev1",
                        status="reviewed",
                        with_round_one_review=True,
                    )
                    before = spec_path.read_text(encoding="utf-8")

                    args = mod.build_parser().parse_args(
                        [
                            "start",
                            "sprev1",
                            "--action",
                            "review",
                            "--repo",
                            str(repo),
                            "--prepare-only",
                        ]
                    )
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                        (
                            mock.patch.object(
                                kiro_runipd,
                                "preflight_kiro_qualification",
                                return_value=(mock.Mock(to_dict=lambda: {}), None),
                            )
                            if host_name == "kiro"
                            else contextlib.nullcontext()
                        ),
                    ):
                        run_dir = Path(mod.initialize_run(args))

                    state = json.loads((run_dir / "state.json").read_text("utf-8"))
                    self.assertEqual(len(state["queue"]), 1)
                    entry = state["queue"][0]
                    self.assertEqual(entry["id6"], "sprev1")
                    self.assertEqual(entry["artifact_type"], "spec")
                    self.assertEqual(entry["action"], "review")
                    self.assertEqual(entry["review_handler"], "spec-review")
                    self.assertEqual(entry["status"], "queued")
                    self.assertTrue(entry.get("rereview"))
                    self.assertEqual(entry.get("rereview_baseline_review_count"), 1)
                    self.assertEqual(spec_path.read_text(encoding="utf-8"), before)

    def test_to_review_spec_admitted_for_review_and_sweep(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            _make_spec(repo, id6="sptor1", status="to-review")
            _make_spec(
                repo,
                id6="sprev2",
                status="reviewed",
                order=2,
                with_round_one_review=True,
            )

            # Named to-review spec works on agy and oc without --type
            for host_name, mod in (("agy", agy_runipd), ("oc", oc_runipd)):
                with self.subTest(host=host_name):
                    args = mod.build_parser().parse_args(
                        [
                            "start",
                            "sptor1",
                            "--action",
                            "review",
                            "--repo",
                            str(repo),
                            "--prepare-only",
                        ]
                    )
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                        (
                            mock.patch.object(
                                kiro_runipd,
                                "preflight_kiro_qualification",
                                return_value=(mock.Mock(to_dict=lambda: {}), None),
                            )
                            if host_name == "kiro"
                            else contextlib.nullcontext()
                        ),
                    ):
                        run_dir = Path(mod.initialize_run(args))
                    state = json.loads((run_dir / "state.json").read_text("utf-8"))
                    self.assertEqual(state["queue"][0]["id6"], "sptor1")
                    self.assertEqual(state["queue"][0]["action"], "review")
                    self.assertEqual(state["queue"][0]["status"], "queued")

            # Status sweep with --type spec picks up only to-review, not reviewed
            sweep_args = agy_runipd.build_parser().parse_args(
                [
                    "start",
                    "reviews",
                    "--type",
                    "spec",
                    "--action",
                    "review",
                    "--repo",
                    str(repo),
                    "--prepare-only",
                ]
            )
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                sweep_dir = Path(agy_runipd.initialize_run(sweep_args))
            sweep_state = json.loads((sweep_dir / "state.json").read_text("utf-8"))
            self.assertEqual([e["id6"] for e in sweep_state["queue"]], ["sptor1"])

    def test_reconcile_spec_rereview_requires_fresh_gate_review_event(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            _make_spec(
                repo,
                id6="sprec1",
                status="reviewed",
                with_round_one_review=True,
            )
            run_dir = repo / ".aw" / "records" / "runs" / "fake-run"
            run_dir.mkdir(parents=True)
            item = {
                "id6": "sprec1",
                "artifact_type": "spec",
                "action": "review",
                "review_handler": "spec-review",
                "configured_file": str(
                    next(
                        (repo / ".aw" / "records" / "specs" / "reviewed").glob(
                            "*.spec.md"
                        )
                    ).relative_to(repo)
                ),
                "rereview": True,
                "rereview_baseline_review_count": 1,
            }

            # No new review event appended -> fail closed even though round 1 attestation exists
            stale_item = dict(item)
            disp_stale, _ = runner_shared.reconcile_disposition(
                repo, stale_item, run_dir, exit_code=0
            )
            self.assertEqual(disp_stale, "fail-gate", msg=stale_item)
            self.assertEqual(
                (stale_item.get("refusal") or {}).get("code"),
                "rereview-no-fresh-review",
                msg=stale_item,
            )

            # Append round 2 gate review event -> passes and stays reviewed
            _write_gate_review_record(repo, subject_id="sprec1", round_no=2)
            _append_gate_review_event(repo, id6="sprec1", round_no=2)
            fresh_item = dict(item)
            disp_fresh, _ = runner_shared.reconcile_disposition(
                repo, fresh_item, run_dir, exit_code=0
            )
            self.assertEqual(disp_fresh, "reviewed", msg=fresh_item)

    def test_approved_spec_refusal_message_is_type_aware(self) -> None:
        for host_name, mod in _HOSTS:
            with self.subTest(host=host_name):
                with self.assertRaises(runner_shared.DriverError) as cm:
                    mod.enforce_requested_action(
                        "review",
                        [("spapp1", "approved", "plan")],
                        artifact_types={"spapp1": "spec"},
                    )
                msg = str(cm.exception)
                self.assertIn("--action review is illegal for 1 selected item(s)", msg)
                self.assertNotIn("only for a to-review or draft plan", msg)
                self.assertIn("aw specs set to-review spapp1", msg)
                self.assertIn("--type spec", msg)
                self.assertIn("awaits human approval", msg)
                self.assertIn("runs 'plan'", msg)

    def test_spec_rereview_keeps_reviewed_status_during_execute_item(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            spec_path = _make_spec(
                repo,
                id6="spnodm",
                status="reviewed",
                with_round_one_review=True,
            )
            args = oc_runipd.build_parser().parse_args(
                [
                    "start",
                    "spnodm",
                    "--action",
                    "review",
                    "--repo",
                    str(repo),
                    "--prepare-only",
                ]
            )
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                run_dir = Path(oc_runipd.initialize_run(args))
            state = json.loads((run_dir / "state.json").read_text("utf-8"))
            state.setdefault("options", {})["isolate_worktree"] = False
            item = state["queue"][0]
            self.assertTrue(item.get("rereview"))
            self.assertEqual(item["artifact_type"], "spec")

            seen_status: dict[str, str | None] = {}

            def fake_run(st, rd, it, p_rec, prompt_file, att_no, *a, **kw):
                work_root = Path(
                    kw.get("work_dir")
                    or (st.get("review_sweep_lane") or {}).get("worktree")
                    or st["repo"]
                )
                ctx = artifact_meta.legacy_context(work_root)
                seen_status["before"] = artifact_meta.read(
                    it["id6"], project_context=ctx
                ).status
                _write_gate_review_record(work_root, subject_id=it["id6"], round_no=2)
                _append_gate_review_event(work_root, id6=it["id6"], round_no=2)
                subprocess.run(["git", "add", "."], cwd=work_root, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "round 2 spec review"],
                    cwd=work_root,
                    check=True,
                )
                return 0, "ses-spec", str(rd / "log"), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_run):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(seen_status.get("before"), "reviewed")
            self.assertEqual(item["status"], "reviewed")
            self.assertTrue(spec_path.is_file())

    def test_bare_review_sweep_includes_to_review_ipds_and_specs_all_hosts(
        self,
    ) -> None:
        for host_name, mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = _init_repo(Path(td))
                    rb = RecordBuilder(repo)
                    rb.plan(
                        id6="pltor1",
                        title="Plan awaiting review",
                        set="planset",
                        order=1,
                        status="to-review",
                    )
                    _make_spec(repo, id6="sptor2", status="to-review")
                    _make_spec(
                        repo,
                        id6="sprev3",
                        status="reviewed",
                        order=2,
                        with_round_one_review=True,
                    )

                    # Bare `reviews` (no --type, no --allow-mixed) sweeps BOTH to-review IPD and to-review spec
                    args = mod.build_parser().parse_args(
                        [
                            "start",
                            "reviews",
                            "--action",
                            "review",
                            "--repo",
                            str(repo),
                            "--prepare-only",
                        ]
                    )
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                        (
                            mock.patch.object(
                                kiro_runipd,
                                "preflight_kiro_qualification",
                                return_value=(mock.Mock(to_dict=lambda: {}), None),
                            )
                            if host_name == "kiro"
                            else contextlib.nullcontext()
                        ),
                    ):
                        run_dir = Path(mod.initialize_run(args))
                    state = json.loads((run_dir / "state.json").read_text("utf-8"))
                    self.assertEqual(
                        [e["id6"] for e in state["queue"]],
                        ["pltor1", "sptor2"],
                    )
                    self.assertEqual(
                        [e["artifact_type"] for e in state["queue"]],
                        ["ipd", "spec"],
                    )

                    # Explicit --type ipd narrows to IPD only
                    args_ipd = mod.build_parser().parse_args(
                        [
                            "start",
                            "reviews",
                            "--type",
                            "ipd",
                            "--action",
                            "review",
                            "--repo",
                            str(repo),
                            "--prepare-only",
                        ]
                    )
                    buf_ipd = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf_ipd),
                        contextlib.redirect_stderr(buf_ipd),
                        (
                            mock.patch.object(
                                kiro_runipd,
                                "preflight_kiro_qualification",
                                return_value=(mock.Mock(to_dict=lambda: {}), None),
                            )
                            if host_name == "kiro"
                            else contextlib.nullcontext()
                        ),
                    ):
                        run_dir_ipd = Path(mod.initialize_run(args_ipd))
                    state_ipd = json.loads(
                        (run_dir_ipd / "state.json").read_text("utf-8")
                    )
                    self.assertEqual([e["id6"] for e in state_ipd["queue"]], ["pltor1"])

                    # `all` with no --type remains IPD-only
                    args_all = mod.build_parser().parse_args(
                        [
                            "start",
                            "all",
                            "--repo",
                            str(repo),
                            "--prepare-only",
                        ]
                    )
                    buf_all = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf_all),
                        contextlib.redirect_stderr(buf_all),
                        (
                            mock.patch.object(
                                kiro_runipd,
                                "preflight_kiro_qualification",
                                return_value=(mock.Mock(to_dict=lambda: {}), None),
                            )
                            if host_name == "kiro"
                            else contextlib.nullcontext()
                        ),
                    ):
                        run_dir_all = Path(mod.initialize_run(args_all))
                    state_all = json.loads(
                        (run_dir_all / "state.json").read_text("utf-8")
                    )
                    self.assertEqual([e["id6"] for e in state_all["queue"]], ["pltor1"])


if __name__ == "__main__":
    unittest.main()

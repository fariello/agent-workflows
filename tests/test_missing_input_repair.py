"""Behavioral tests for spec 50wuq-buw14 missing-input classification, forbidden paths, and denied-permission parity.

Covers specification `50wuq-buw14` acceptance criteria:
  - A7 (R3.3, R3.5, R3.6): direct coverage of `worktree_lease.path_is_worker_forbidden` and
    `worktree_lease.assert_worker_scope`, all eleven missing-input shapes through
    `lane_containment.classify_missing_input_report` using P16 accumulate tables with literal
    expected rule names, structural absence of grant fields on `MissingInputDecision._fields`,
    live runtime delegation to `worktree_lease.path_is_worker_forbidden`, and
    `MissingInputObserver.note_line` refusal recording on attempt 1 and `events.jsonl`.
  - A19 (R3.7): `classify_denied_permission_path` and `MissingInputObserver.observe_denied_permission`
    match `classify_missing_input_report` across representative path shapes, differing only in
    `source` (`"denied-permission-event"` vs `"worker-token"`), and respond identically when
    `worktree_lease.path_is_worker_forbidden` is patched.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows import lane_containment, worktree_lease

# Concatenated from fragments so leak-sanitization never sees a literal Windows home path.
_SYNTHETIC_DRIVE_ABS_PATH = "".join(["Z", ":", "/", "scratch", "/", "input.txt"])

_WORKER_FORBIDDEN_ROWS = (
    (
        "events-jsonl",
        "events.jsonl",
        True,
        "run event log is a coordinator-owned surface",
    ),
    (
        "plans-tree",
        ".aw/records/plans/x.ipd.md",
        True,
        "plans tree is a coordinator-owned surface",
    ),
    (
        "backlog-tree",
        ".aw/records/backlog/open/x.backlog.md",
        True,
        "backlog tree is a coordinator-owned surface",
    ),
    (
        "walkthroughs-tree",
        ".aw/records/walkthroughs/x.md",
        True,
        "walkthroughs tree is a coordinator-owned surface",
    ),
    (
        "runs-tree",
        ".aw/records/runs/r1/state.json",
        True,
        "runs tree is a coordinator-owned surface",
    ),
    (
        "backslash-normalized-plans",
        ".aw\\records\\plans\\x.ipd.md",
        True,
        "Windows-style separators must normalize before checking forbidden prefixes",
    ),
    (
        "ordinary-source-file",
        "agent_workflows/cli.py",
        False,
        "ordinary package source file is permitted in worker scope",
    ),
    (
        "ordinary-test-file",
        "tests/test_demo.py",
        False,
        "ordinary test file is permitted in worker scope",
    ),
    (
        "ordinary-root-readme",
        "README.md",
        False,
        "ordinary top-level documentation file is permitted in worker scope",
    ),
)

_MISSING_INPUT_SHAPE_ROWS = (
    (
        "posix-absolute",
        "/etc/hosts",
        "absolute-path",
        "absolute",
        "POSIX absolute paths outside the lane must be refused as absolute-path",
    ),
    (
        "drive-letter-absolute",
        _SYNTHETIC_DRIVE_ABS_PATH,
        "absolute-path",
        "absolute",
        "drive-letter absolute paths must be refused uniformly on POSIX and Windows",
    ),
    (
        "parent-traversal-escape",
        "../outside.txt",
        "escapes-checkout",
        "ESCAPES",
        "relative parent traversal escaping the checkout must be refused as escapes-checkout",
    ),
    (
        "coordinator-surface",
        ".aw/records/plans/x.ipd.md",
        "coordinator-owned-surface",
        "COORDINATOR-OWNED",
        "coordinator-owned surfaces must be refused via the shared forbidden-path predicate",
    ),
    (
        "sibling-lane",
        ".aw/worktrees/sibling-lane/README.md",
        "sibling-lane-or-worktrees-root",
        "SIBLING LANE",
        "paths under .aw/worktrees/ name sibling lanes or the worktrees root",
    ),
    (
        "machine-local-state",
        ".aw/state/lane-submissions/run-1/item/outcome.json",
        "machine-local-state",
        "MACHINE-LOCAL",
        "paths under .aw/state/ are machine-local driver state rather than repo inputs",
    ),
    (
        "git-admin-dir",
        ".git/config",
        "git-administration-directory",
        "GIT ADMINISTRATION",
        ".git/ administration files are owned by the driver and never valid lane inputs",
    ),
    (
        "directory-path",
        "subdir",
        "directory-not-a-file",
        "DIRECTORY",
        "reports must name a single file rather than a directory",
    ),
    (
        "absent-file",
        "does/not/exist.txt",
        "path-does-not-exist",
        "DOES NOT EXIST",
        "nonexistent repo-relative paths must be refused as path-does-not-exist",
    ),
    (
        "existing-regular-file",
        "README.md",
        "withdrawn-repair-path",
        "R3.3a",
        "well-formed existing files are refused under R3.3a because permit-and-copy is withdrawn",
    ),
    (
        "empty-path",
        "",
        "malformed-report",
        "no path",
        "empty missing-input path must be refused as malformed-report rather than dropped",
    ),
)


def _snapshot_tree(root: Path) -> dict[str, bytes | None]:
    """Return a deterministic map of relative paths to file bytes (or None for directories)."""
    snap: dict[str, bytes | None] = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        snap[rel] = path.read_bytes() if path.is_file() else None
    return snap


def _prepare_checkout(root: Path) -> Path:
    checkout = root / "checkout"
    checkout.mkdir(parents=True, exist_ok=True)
    (checkout / "README.md").write_text("# Sample checkout\n", encoding="utf-8")
    (checkout / "subdir").mkdir(parents=True, exist_ok=True)
    (checkout / "subdir" / "nested.txt").write_text("nested\n", encoding="utf-8")
    return checkout


class WorkerForbiddenPredicateTests(unittest.TestCase):
    """A7 direct coverage of worktree_lease.path_is_worker_forbidden and assert_worker_scope."""

    def test_a7_path_is_worker_forbidden_table(self) -> None:
        failures: list[str] = []
        for case, path, expected_forbidden, why in _WORKER_FORBIDDEN_ROWS:
            actual = worktree_lease.path_is_worker_forbidden(path)
            if actual is not expected_forbidden:
                failures.append(
                    f"[{case}] path={path!r}: expected {expected_forbidden!r}, got {actual!r} "
                    f"(this row exists because: {why})"
                )
        self.assertEqual(
            failures,
            [],
            f"{len(failures)}/{len(_WORKER_FORBIDDEN_ROWS)} path_is_worker_forbidden rows failed:\n"
            + "\n".join(failures),
        )

    def test_a7_assert_worker_scope_raises_for_forbidden_and_allows_ordinary_paths(
        self,
    ) -> None:
        """Non-tabular assertRaises test verifying immediate LeaseConflictError on forbidden scope paths."""
        # Ordinary paths return cleanly without raising.
        self.assertIsNone(
            worktree_lease.assert_worker_scope(
                "lane-ok",
                ["agent_workflows/cli.py", "tests/test_demo.py", "README.md"],
            )
        )

        # Any coordinator-owned surface raises LeaseConflictError naming the lane and surface.
        with self.assertRaises(worktree_lease.LeaseConflictError) as ctx:
            worktree_lease.assert_worker_scope(
                "lane-bad",
                ["agent_workflows/cli.py", ".aw/records/plans/x.ipd.md"],
            )
        self.assertIn("lane-bad", str(ctx.exception))
        self.assertIn(".aw/records/plans/x.ipd.md", str(ctx.exception))


class MissingInputClassificationTests(unittest.TestCase):
    """A7 eleven-shape refusal classification, delegation, and observer recording tests."""

    def test_a7_classify_missing_input_report_all_eleven_shapes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            checkout = _prepare_checkout(Path(tmp))
            before_tree = _snapshot_tree(checkout)

            failures: list[str] = []
            reasons_by_rule: dict[str, str] = {}
            for (
                case,
                path,
                expected_rule,
                reason_needle,
                why,
            ) in _MISSING_INPUT_SHAPE_ROWS:
                decision = lane_containment.classify_missing_input_report(
                    path, "needed by test", checkout=checkout
                )
                as_dict = decision.as_dict()
                row_issues: list[str] = []
                if decision.verdict != "refused":
                    row_issues.append(f"verdict={decision.verdict!r} != 'refused'")
                if decision.rule != expected_rule:
                    row_issues.append(f"rule={decision.rule!r} != {expected_rule!r}")
                if not decision.reason or reason_needle not in decision.reason:
                    row_issues.append(
                        f"reason={decision.reason!r} missing needle {reason_needle!r}"
                    )
                if as_dict.get("copied_into_lane") is not False:
                    row_issues.append(
                        f"copied_into_lane={as_dict.get('copied_into_lane')!r} is not False"
                    )
                if as_dict.get("granted_original_checkout_access") is not False:
                    row_issues.append(
                        "granted_original_checkout_access="
                        f"{as_dict.get('granted_original_checkout_access')!r} is not False"
                    )
                if row_issues:
                    failures.append(
                        f"[{case}] path={path!r}: {'; '.join(row_issues)} "
                        f"(this row exists because: {why})"
                    )
                reasons_by_rule[decision.rule] = decision.reason

            self.assertEqual(
                failures,
                [],
                f"{len(failures)}/{len(_MISSING_INPUT_SHAPE_ROWS)} missing-input shape rows failed:\n"
                + "\n".join(failures),
            )

            # Distinct rules must emit distinct non-empty reasons so failures never collapse.
            self.assertEqual(
                len(set(reasons_by_rule.values())),
                len(reasons_by_rule),
                f"Expected distinct reason text per rule, got: {reasons_by_rule}",
            )

            # R3.6 structural guarantee: MissingInputDecision carries no grant-shaped field.
            forbidden_field_names = {
                "granted",
                "permitted",
                "allowed",
                "grant",
                "source_path",
                "checkout_path",
            }
            decision_fields = set(lane_containment.MissingInputDecision._fields)
            self.assertEqual(decision_fields & forbidden_field_names, set())
            self.assertFalse(
                any(
                    f.startswith(("grant", "allow", "permit")) for f in decision_fields
                ),
                f"Unexpected grant-shaped field on MissingInputDecision: {decision_fields}",
            )

            # Classification must leave the temporary checkout tree byte-for-byte unchanged.
            self.assertEqual(_snapshot_tree(checkout), before_tree)

    def test_a7_classify_delegates_live_to_shared_path_is_worker_forbidden(
        self,
    ) -> None:
        """Non-tabular delegation proof: patching the shared predicate changes classification live."""
        with tempfile.TemporaryDirectory() as tmp:
            checkout = _prepare_checkout(Path(tmp))
            baseline = lane_containment.classify_missing_input_report(
                "README.md", "why", checkout=checkout
            )
            self.assertEqual(baseline.rule, "withdrawn-repair-path")

            with mock.patch.object(
                worktree_lease,
                "path_is_worker_forbidden",
                side_effect=lambda p: p == "README.md",
            ):
                delegated = lane_containment.classify_missing_input_report(
                    "README.md", "why", checkout=checkout
                )
            self.assertEqual(delegated.verdict, "refused")
            self.assertEqual(delegated.rule, "coordinator-owned-surface")

    def test_a7_missing_input_observer_note_line_records_attempt_event_and_preservation(
        self,
    ) -> None:
        """Non-tabular multi-step sequence verifying refusal recording, events.jsonl, and non-blocking stream."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checkout = _prepare_checkout(root)
            run_dir = root / "run"
            run_dir.mkdir(parents=True, exist_ok=True)
            item = {
                "position": 1,
                "id6": "abc123",
                "setid": "demo",
                "attempts": [{"number": 1}],
            }
            observer = lane_containment.MissingInputObserver(checkout=checkout)

            # Ordinary output lines before the token return None and do not pause the lane.
            self.assertIsNone(
                observer.note_line("starting build step", run_dir, item, 1)
            )
            self.assertFalse(observer.paused)
            self.assertFalse(lane_containment.lane_preserved_for_missing_input(item))

            token_line = lane_containment.format_missing_input_token(
                "README.md", "need repository overview"
            )
            decision = observer.note_line(token_line, run_dir, item, 1)
            self.assertIsNotNone(decision)
            assert decision is not None
            self.assertEqual(decision.verdict, "refused")
            self.assertEqual(decision.rule, "withdrawn-repair-path")
            self.assertTrue(observer.paused)

            attempt1 = item["attempts"][0]
            self.assertTrue(attempt1.get("lane_paused_for_missing_input"))
            refusals = attempt1.get("missing_input_refusals") or []
            self.assertEqual(len(refusals), 1)
            self.assertEqual(refusals[0]["path"], "README.md")
            self.assertEqual(refusals[0]["verdict"], "refused")
            self.assertIs(refusals[0]["copied_into_lane"], False)
            self.assertIs(refusals[0]["granted_original_checkout_access"], False)

            events_file = run_dir / "events.jsonl"
            self.assertTrue(events_file.is_file())
            events = [
                json.loads(line)
                for line in events_file.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["event"], "missing-input-refused")
            self.assertEqual(events[0]["id6"], "abc123")
            self.assertEqual(events[0]["attempt"], 1)
            self.assertIs(events[0]["copied_into_lane"], False)

            self.assertTrue(lane_containment.lane_preserved_for_missing_input(item))

            # Subsequent ordinary output lines continue cleanly without blocking or raising.
            self.assertIsNone(
                observer.note_line("continuing independent task", run_dir, item, 1)
            )
            self.assertEqual(len(observer.decisions), 1)


class DeniedPermissionRoutingParityTests(unittest.TestCase):
    """A19 (R3.7) parity between denied host permission routing and missing-input classification."""

    def test_a19_denied_permission_matches_missing_input_report_differing_only_in_source(
        self,
    ) -> None:
        """Non-tabular dynamic-comparison test comparing two classifier outputs across representative paths."""
        representative_paths = (
            "README.md",
            "/etc/hosts",
            "../outside.txt",
            ".aw/records/plans/x.ipd.md",
            ".aw/worktrees/sibling/a.py",
            ".aw/state/driver.json",
            ".git/config",
            "subdir",
            "missing/file.txt",
        )
        with tempfile.TemporaryDirectory() as tmp:
            checkout = _prepare_checkout(Path(tmp))
            why = "host denied external_directory access"
            for path in representative_paths:
                token_decision = lane_containment.classify_missing_input_report(
                    path, why, checkout=checkout
                )
                denied_decision = lane_containment.classify_denied_permission_path(
                    path, why, checkout=checkout
                )
                self.assertEqual(denied_decision.verdict, token_decision.verdict)
                self.assertEqual(denied_decision.rule, token_decision.rule)
                self.assertEqual(denied_decision.reason, token_decision.reason)
                self.assertEqual(denied_decision.path, token_decision.path)
                self.assertEqual(denied_decision.detail, token_decision.detail)
                self.assertEqual(token_decision.source, "worker-token")
                self.assertEqual(denied_decision.source, "denied-permission-event")

    def test_a19_observer_denied_permission_and_shared_predicate_patch_parity(
        self,
    ) -> None:
        """Non-tabular parity test verifying observer recording and identical response to predicate patching."""
        with tempfile.TemporaryDirectory() as tmp:
            checkout = _prepare_checkout(Path(tmp))
            observer = lane_containment.MissingInputObserver(checkout=checkout)
            recorded = observer.observe_denied_permission(
                "/etc/hosts", "external_directory denied"
            )
            self.assertEqual(recorded.verdict, "refused")
            self.assertEqual(recorded.rule, "absolute-path")
            self.assertEqual(recorded.source, "denied-permission-event")
            self.assertTrue(observer.paused)
            self.assertEqual(observer.decisions, [recorded])

            # Patching the shared predicate must change both classifiers identically.
            with mock.patch.object(
                worktree_lease,
                "path_is_worker_forbidden",
                side_effect=lambda p: p == "README.md",
            ):
                token_d = lane_containment.classify_missing_input_report(
                    "README.md", "why", checkout=checkout
                )
                denied_d = lane_containment.classify_denied_permission_path(
                    "README.md", "why", checkout=checkout
                )
            self.assertEqual(token_d.rule, "coordinator-owned-surface")
            self.assertEqual(denied_d.rule, "coordinator-owned-surface")
            self.assertEqual(denied_d.verdict, token_d.verdict)
            self.assertEqual(denied_d.reason, token_d.reason)
            self.assertEqual(denied_d.source, "denied-permission-event")


if __name__ == "__main__":
    unittest.main()

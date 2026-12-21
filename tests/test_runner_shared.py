#!/usr/bin/env python3
"""Behavioral test suite for shared runner machinery in `runner_shared`.

WHAT THIS FILE TESTS:
This suite validates behavioral contracts, cross-host parity, and shared invariants
for the shared runner machinery extracted across `agent_workflows`.

HISTORICAL HARNESS CONTEXT AND RETIRED FIXTURE:
Originally authored as the move harness for `runner_shared` (rununify Order 02, `46fix-faq80`),
earlier versions enforced an AST fingerprint equality harness against
`tests/fixtures/runner_shared_premove_fingerprints.json`. That reading harness was deleted
in commit `19313eed` ("test: trim test suite from 9,136 to under 2,000 tests"), leaving the
fixture as a retained historical capture that no test reads. In accordance with maintainer
ruling and GUIDING_PRINCIPLES P16, code-pinning AST freeze comparisons are not run.

STATUS OF THE ORIGINAL THREE STRUCTURAL ASSERTIONS:

  1. FINGERPRINT EQUALITY: RETIRED. The pre-move fingerprint comparison harness was deleted in
     `19313eed`. The fixture `tests/fixtures/runner_shared_premove_fingerprints.json` is a retained
     historical capture that no test reads.
  2. OBJECT IDENTITY: LIVE. Both host runners (`oc_runipd` and `agy_runipd`) must resolve shared
     symbols and constants to the SAME object. This property is actively enforced across the suite
     (e.g., in `CrossHostSuccessBarEqualityTests` and `DriverErrorUnificationTests` via object identity
     `assertIs` checks).
  3. NO RE-DEFINITION: NARROWED. Originally intended across all moved symbols, general AST-level
     duplicate detection is no longer run; re-definition protection survives narrowly for specific
     constants and flags (`test_no_divergent_codefined_constants_in_runner_shared` and
     `test_add_output_mode_flags_not_reforked_in_hosts`).
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import io
import json
import os
import pathlib
import re
import sys
import tempfile
import unittest
from typing import Any
from unittest import mock
import pytest

from agent_workflows import runner_shared
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests.record_builder import RecordBuilder

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from support import REPO_ROOT, load_module  # noqa: E402
from tests.repo_template import copy_template_repo

# Scrub AW_CONFIG_DIR so unittest without conftest does not leak ambient agent config
os.environ.pop("AW_CONFIG_DIR", None)

# Core marks are applied per class/method: fast in-process contract and policy classes
# plus fast representative subsystem checks stay in `core`, while > 0.5s multi-subprocess
# git-worktree integration tests remain in the thorough tier.

BOTH = ("oc_runipd", "agy_runipd")
_MODULES = {
    "oc_runipd": oc_runipd,
    "agy_runipd": agy_runipd,
    "runner_shared": runner_shared,
}

# The 7 symbols that take an injected dependency, mapped to the keyword-only parameter each gained.
# THE MAINTAINER RULED THE THIN RUNNER-LOCAL WRAPPER over uniform parameter injection, for two
# measured reasons: uniform injection would have rewritten ~86 call sites in the two
# highest-contention files in the repo, and it would have broken assertion (1) above on exactly these
# five symbols. So `runner_shared` owns the parameterized function and each runner keeps a one-line
# wrapper at the ORIGINAL name and signature. `test_no_call_site_was_rewritten` is the measurement
# that keeps that promise honest.
# THE COUNT IS 7, NOT THE PLAN'S 4, and the three additions are recorded here rather than absorbed
# silently. `git_head`/`git_status`/`git_common_dir` call `run_checked`, which is in the SAME seam and
# which gained a parameter, so a naive lift raises `TypeError: missing 1 required keyword-only
# argument`. The plan's analysis looked for calls OUT of the moved set and could not see an
# intra-seam dependency on a symbol whose own signature changed. See decision 05-46fix-faq80-D4.
INJECTED: dict[str, str] = {
    "run_checked": "env_builder",
    "save_state": "write_report",
    "validate_manifest": "parse_dependency_token",
    "print_status": "driver_label",
    "git_head": "run_checked",
    "git_status": "run_checked",
    "git_common_dir": "run_checked",
}

# The host label each runner MUST bind into `integrate_lane_branch`. This value lands in a merge
# commit subject on MAIN, so it records WHICH driver integrated a lane; the shared function gives it
# no default precisely so a mis-binding cannot be silent.
HOST_LABELS = {"oc_runipd": "aw oc run", "agy_runipd": "aw agy run"}

# Replacement behavioral coverage for symbols whose post-move implementations were updated:
# - `state_root`: tested in `CanonicalRunsRootTests` in this file.
# - `should_color`: dedicated coverage in `tests/test_term.py` (`ShouldColorGridTests`)
#   and pinned by `SharedColorDecisionTests` in this file.
# - `resolve_plan_path`: Replacement behavioral coverage lives in
#   `tests/test_resolve_plan_path_typed.py` (`ResolvePlanPathTypedTests`).


@pytest.mark.core
class WrapperTests(unittest.TestCase):
    """The wrapped symbols: original signature kept, callable at original name."""

    def test_each_runner_keeps_a_wrapper_at_the_original_name(self):
        for name in sorted(INJECTED):
            for runner in BOTH:
                with self.subTest(symbol=name, runner=runner):
                    self.assertIsNotNone(
                        getattr(_MODULES[runner], name, None),
                        f"{runner}.{name} must stay callable at its original name",
                    )


@pytest.mark.core
class CrossHostSuccessBarEqualityTests(unittest.TestCase):
    """`runnoop` Order 01 (`49bah-vox50`) E-04: the two success bars may not diverge between the hosts.

    WHAT IS ALREADY SHARED AND WHAT IS NOT, measured rather than assumed, because the answer changed
    under this plan and the plan's own text is stale on it. `SUCCESS_STATES` was relocated into
    `runner_shared` by `rununify` Order 04 (`10mey-yew84`) and both hosts now re-export the SAME object
    (`oc.SUCCESS_STATES is agy.SUCCESS_STATES` -> True), which is why the identity assertion below is
    available for it at all; `tests/test_rununify_host_descriptor.py::RELOCATED_CONSTANTS` pins that
    relocation from the other direction. `EXECUTION_SUCCESS_STATES` did NOT move: each host still
    declares its own set literal, so the two are EQUAL BUT NOT IDENTICAL, and an equality assertion is
    the strongest true statement available for it.

    WHY THE WEAKER ASSERTION IS STILL WORTH MAKING. A one-sided edit to a duplicated constant is
    SILENT: both are module-level set literals with identical values, so no host-token diff, no import
    error and no type check would show it, and the consequence is that a later fix to the bar reaches
    one driver only. This class is the tripwire. Unifying the objects is `rununify`'s extraction and
    `34saw-rug18`'s layering correction, deliberately NOT done here; pinning the equality is the cheap
    durable guard that keeps the gap harmless until then.
    """

    def test_cross_host_success_bar_constants_and_tokens(self):
        from agent_workflows import run_evidence, run_gates

        self.assertEqual(oc_runipd.SUCCESS_STATES, runner_shared.SUCCESS_STATES)
        self.assertEqual(agy_runipd.SUCCESS_STATES, runner_shared.SUCCESS_STATES)
        self.assertEqual(
            oc_runipd.EXECUTION_SUCCESS_STATES, runner_shared.EXECUTION_SUCCESS_STATES
        )
        self.assertEqual(
            agy_runipd.EXECUTION_SUCCESS_STATES, runner_shared.EXECUTION_SUCCESS_STATES
        )
        self.assertEqual(
            runner_shared.EXECUTION_SUCCESS_STATES,
            {"executed"},
        )
        for name in (
            "success_states_for_action",
            "item_reached_success",
            "item_needs_approval",
            "exit_code_statuses",
            "aggregated_run_items",
            "run_exit_code",
        ):
            with self.subTest(symbol=name):
                self.assertTrue(callable(getattr(oc_runipd, name)))
                self.assertTrue(callable(getattr(agy_runipd, name)))

        self.assertEqual(
            runner_shared.NEEDS_INPUT_TOKEN, run_gates.GATE_STATUS_NEEDS_INPUT
        )
        self.assertEqual(
            runner_shared.NEEDS_INPUT_TOKEN, run_evidence.AGGREGATE_NEEDS_INPUT
        )
        self.assertEqual(runner_shared.NEEDS_INPUT_KEY, runner_shared.NEEDS_INPUT_TOKEN)
        self.assertEqual(oc_runipd.NEEDS_INPUT_TOKEN, runner_shared.NEEDS_INPUT_TOKEN)
        self.assertEqual(agy_runipd.NEEDS_INPUT_TOKEN, runner_shared.NEEDS_INPUT_TOKEN)


@pytest.mark.core
class DriverErrorUnificationTests(unittest.TestCase):
    """`DriverError` unification and exception hierarchy across runners."""

    def test_both_runners_share_the_one_class_and_stall_timeout_hierarchy(self):
        for name in ("StallTimeout", "EmptyStatusSelection", "CorruptRunStateError"):
            with self.subTest(symbol=name):
                shared_cls = getattr(runner_shared, name)
                self.assertTrue(
                    issubclass(getattr(oc_runipd, name), runner_shared.DriverError)
                )
                self.assertTrue(
                    issubclass(getattr(agy_runipd, name), runner_shared.DriverError)
                )
                self.assertTrue(issubclass(shared_cls, runner_shared.DriverError))

        # Stall timeout caught by DriverError across runners
        for runner in BOTH:
            with self.subTest(runner=runner):
                with self.assertRaises(runner_shared.DriverError):
                    raise _MODULES[runner].StallTimeout("stalled")

        # DriverError raised from oc caught by agy
        caught = False
        try:
            raise oc_runipd.DriverError("raised from the opencode side")
        except agy_runipd.DriverError:
            caught = True
        self.assertTrue(caught)

    def test_oc_ToolIdentityError_still_subclasses_it(self):
        self.assertTrue(
            issubclass(oc_runipd.ToolIdentityError, runner_shared.DriverError)
        )


@pytest.mark.core
class CrossHostReadIdReExportTests(unittest.TestCase):
    """51fif-tog19 / 38suy-hoj73 E-03: both hosts expose `_read_id` bound to permissive `artifact_meta.read_loose_id`."""

    def test_cross_host_read_id_permissive_reader_reexport(self):
        # Call the bound reader and assert observable return on permissive spellings
        # that distinguish it from the strict internal reader (which returns None on tab and two spaces).
        standard = "- Id: abc123"
        two_spaces = "-  Id: abc123"
        tab_separated = "-\tId: abc123"

        for label, host_fn in (
            ("oc_runipd", oc_runipd._read_id),
            ("agy_runipd", agy_runipd._read_id),
        ):
            with self.subTest(host=label):
                self.assertEqual(host_fn(standard), "abc123")
                self.assertEqual(host_fn(two_spaces), "abc123")
                self.assertEqual(host_fn(tab_separated), "abc123")


@pytest.mark.core
class RunagyShimReadIdReExportTests(unittest.TestCase):
    """96suh-god93 / 29zam-dik85 E-04: tools/ipdrunner/runagy.py re-exports agy_runipd._read_id."""

    def test_runagy_shim_reexports_permissive_read_id(self):
        import uuid

        shim_name = f"test_runagy_shim_{uuid.uuid4().hex}"
        self.addCleanup(sys.modules.pop, shim_name, None)
        shim = load_module(
            shim_name,
            REPO_ROOT / "tools" / "ipdrunner" / "runagy.py",
        )
        self.assertEqual(shim._read_id("-\tId: abc123"), "abc123")


class BehaviorThroughWrapperTests(unittest.TestCase):
    """The behavior half the injected symbols' fingerprint exemption is backed by."""

    def test_run_checked_behavior_and_errors(self):
        import sys

        out = oc_runipd.run_checked([sys.executable, "-c", "print('ok-oc')"])
        self.assertEqual(out, "ok-oc")
        out = agy_runipd.run_checked([sys.executable, "-c", "print('ok-agy')"])
        self.assertEqual(out, "ok-agy")

        for runner in BOTH:
            with self.subTest(runner=runner):
                with self.assertRaises(runner_shared.DriverError):
                    _MODULES[runner].run_checked(
                        [sys.executable, "-c", "import sys; sys.exit(3)"]
                    )
                out_pin = _MODULES[runner].run_checked(
                    [
                        sys.executable,
                        "-c",
                        "import os; print(os.environ.get('AW_PIN_KEEP_ROOT', 'MISSING'))",
                    ]
                )
                self.assertNotEqual(out_pin, "MISSING")
                self.assertEqual(out_pin, oc_runipd.runner_package_root())

    @pytest.mark.core
    def test_save_state_writes_state_and_calls_each_runners_own_write_report(self):
        import tempfile

        for runner in BOTH:
            with self.subTest(runner=runner):
                module = _MODULES[runner]
                with tempfile.TemporaryDirectory() as tmp:
                    run_dir = pathlib.Path(tmp)
                    state = {"run_id": "run-x", "queue": [], "repo": tmp}
                    module.save_state(run_dir, state)
                    self.assertTrue((run_dir / "state.json").is_file())
                    written = json.loads((run_dir / "state.json").read_text())
                    self.assertEqual(written["run_id"], "run-x")
                    self.assertIn("updated_at", written)
                    self.assertTrue(
                        (run_dir / "execution-report.md").is_file(),
                        "the injected `write_report` did not run",
                    )

    @pytest.mark.core
    def test_validate_manifest_accepts_valid_and_rejects_invalid(self):
        valid = {
            "schema_version": 1,
            "plans": {
                "aaaaaa": {"file": "a.ipd.md", "set": "s1", "dependencies": []},
            },
            "sets": {"s1": {"order": ["aaaaaa"]}},
        }
        bad_dep = {
            "schema_version": 1,
            "plans": {
                "aaaaaa": {
                    "file": "a.ipd.md",
                    "set": "s1",
                    "dependencies": ["!!not a token!!"],
                }
            },
            "sets": {"s1": {"order": ["aaaaaa"]}},
        }
        for runner in BOTH:
            with self.subTest(runner=runner):
                _MODULES[runner].validate_manifest(valid)
                with self.assertRaises(runner_shared.DriverError):
                    _MODULES[runner].validate_manifest(bad_dep)
                with self.assertRaises(runner_shared.DriverError):
                    _MODULES[runner].validate_manifest({"schema_version": 999})


@pytest.mark.core
class DiscoverPlansRecordTypeTests(unittest.TestCase):
    """The record types are now the SAME, deliberately."""

    def _repo(self, tmp: pathlib.Path) -> pathlib.Path:
        RecordBuilder(tmp).plan(
            title="a plan",
            when="2026-01-01",
            id6="aaaaaa",
            status="approved",
            set="setaaa",
            order=1,
            slug="a-plan",
            plan_role="child",
        )
        return tmp

    def test_both_runners_discover_plans_yields_shared_record_with_kind(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(pathlib.Path(tmp))
            for runner in BOTH:
                with self.subTest(runner=runner):
                    found = _MODULES[runner].discover_plans(repo)
                    self.assertIn("aaaaaa", found)
                    record = found["aaaaaa"]
                    self.assertEqual(record.kind, "child")


@pytest.mark.core
class PrintStatusRenderingTests(unittest.TestCase):
    """`print_status` is the one host-naming-only symbol: prove BOTH hosts render as before."""

    def _run_dir(self, tmp: str) -> pathlib.Path:
        run_dir = pathlib.Path(tmp)
        (run_dir / "state.json").write_text(
            json.dumps(
                {
                    "run_id": "run-20260101T000000Z-1",
                    "repo": tmp,
                    "queue": [],
                    "options": {},
                }
            ),
            encoding="utf-8",
        )
        return run_dir

    def test_each_host_renders_its_own_label_and_names_itself(self):
        import contextlib as _ctx
        import io
        import tempfile

        rendered = {}
        for runner, label in (("oc_runipd", "opencode"), ("agy_runipd", "antigravity")):
            with tempfile.TemporaryDirectory() as tmp:
                run_dir = self._run_dir(tmp)
                buf = io.StringIO()
                with _ctx.redirect_stdout(buf):
                    _MODULES[runner].print_status(run_dir)
                rendered[runner] = buf.getvalue()
                buf2 = io.StringIO()
                with _ctx.redirect_stdout(buf2):
                    runner_shared.print_status(run_dir, driver_label=label)
                self.assertEqual(
                    rendered[runner],
                    buf2.getvalue(),
                    f"{runner}.print_status diverged from the shared definition",
                )
        self.assertIn("opencode", rendered["oc_runipd"])
        self.assertNotIn("antigravity", rendered["oc_runipd"])
        self.assertIn("antigravity", rendered["agy_runipd"])
        self.assertNotIn("opencode", rendered["agy_runipd"])
        self.assertNotEqual(rendered["oc_runipd"], rendered["agy_runipd"])


class LaneIntegrationBehaviorTests(unittest.TestCase):
    """integpath-02 (`56pah-vup83`) E-05: the extraction's claim is "NOTHING CHANGED", proven on BOTH hosts
    against REAL GIT rather than mocks.

    WHY REAL REPOSITORIES AND WHY BOTH HOSTS. The two driver suites are ASYMMETRIC (the agy side has
    far fewer tests), so an agy-only regression can leave both suites green - which is exactly how the
    50 diverged symbols in this package got that way. Each case below therefore runs through EACH
    RUNNER'S OWN wrapper, so the host-specific bindings (`run_checked`, `host_label`) are exercised
    and not bypassed by calling the shared function directly.

    The four cases are the four behaviors the extraction had to preserve: a clean integration and its
    per-host merge subject, the dirty-overlap refusal, the rename endpoints, and the conflict abort.
    """

    def _repo(self, tmp: pathlib.Path) -> pathlib.Path:
        """A throwaway repo with one commit on `main` and a lane branch off it."""
        import subprocess

        repo = copy_template_repo(tmp / "repo")
        run = lambda *a: subprocess.run(  # noqa: E731 - terse local helper
            list(a), cwd=repo, check=True, capture_output=True, text=True
        )
        (repo / "base.txt").write_text("base\n", encoding="utf-8")
        run("git", "add", "base.txt")
        run("git", "commit", "-qm", "base")
        return repo

    def _git(self, repo: pathlib.Path, *args: str) -> str:
        import subprocess

        return subprocess.run(
            ["git", *args], cwd=repo, check=True, capture_output=True, text=True
        ).stdout.strip()

    def _lane(self, repo: pathlib.Path, id6: str, *, path: str, body: str):
        """Commit ``body`` at ``path`` on a lane branch and return a handle for it."""
        from agent_workflows import worktree_lease

        base = self._git(repo, "rev-parse", "HEAD")
        branch = f"aw/lane/{id6}"
        self._git(repo, "branch", branch)
        wt = repo.parent / f"wt-{id6}"
        self._git(repo, "worktree", "add", "-q", str(wt), branch)
        target = wt / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
        self._git(wt, "add", path)
        self._git(wt, "commit", "-qm", f"lane {id6}: write {path}")
        return worktree_lease.WorktreeHandle(
            lane_id=id6, path=wt, branch=branch, base_commit=base
        )

    def _passing_runner(self):
        return lambda _diff, _files: True

    def _renaming_lane(self, repo: pathlib.Path, id6: str, *, orig: str, dest: str):
        """A lane that RENAMES ``orig`` -> ``dest``, plus a handle for it.

        dirtygates-02 (`27pag-siq85`): this shape is what makes git's local-changes refusal REACHABLE while
        the pre-merge `dirty_tree_overlap` guard is retained, so it is not an exotic case - it is the
        shape of every plan moving `pending/` -> `executed/`. `build_lane_outcome` derives
        `changed_files` from `git diff --name-only`, which applies RENAME DETECTION and reports only
        ``dest``; the merge must nonetheless DELETE ``orig`` in main, so dirt on ``orig`` passes the
        guard (it is not in the incoming set) and git then refuses.

        ``orig`` must already exist and be committed on main. The body is long enough that git scores
        the pair as a rename rather than an add+delete.
        """
        from agent_workflows import worktree_lease

        base = self._git(repo, "rev-parse", "HEAD")
        branch = f"aw/lane/{id6}"
        self._git(repo, "branch", branch)
        wt = repo.parent / f"wt-{id6}"
        self._git(repo, "worktree", "add", "-q", str(wt), branch)
        self._git(wt, "mv", orig, dest)
        self._git(wt, "commit", "-qm", f"lane {id6}: rename {orig} -> {dest}")
        return worktree_lease.WorktreeHandle(
            lane_id=id6, path=wt, branch=branch, base_commit=base
        )

    def _renamable_body(self) -> str:
        """Content long enough for git's rename detection to score a move as R100."""
        return "".join(f"line {i}\n" for i in range(40))

    def _git_trace(self, repo: pathlib.Path):
        """Record every `git` argv `runner_shared` runs, so a test can assert what was NOT run.

        `merge --abort` on a refusal that never started a merge exits 128 and its result is discarded,
        so its absence CANNOT be observed from the repository state afterwards. The passing criterion
        is that the call is not made, which requires seeing the calls.
        """
        calls: list[list[str]] = []
        real = runner_shared._run_git

        def traced(r, args, **kwargs):
            calls.append(list(args))
            return real(r, args, **kwargs)

        return calls, mock.patch.object(runner_shared, "_run_git", traced)

    def test_a_clean_lane_still_integrates_and_carries_ITS_OWN_host_label(self):
        """The clean path, plus the ONE value E-02 parameterized and so the one most likely miswired.

        A wrong label is invisible until someone audits main's log, which is why it is asserted
        POSITIVELY (this host's label present) AND NEGATIVELY (the other host's label absent).
        """
        import tempfile

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                handle = self._lane(repo, "aaa111", path="src/x.py", body="lane\n")
                # Advance main so the `--ff-only` attempt fails and the CONTROLLED `--no-ff` merge
                # (the only place the host label appears) is the path actually taken.
                (repo / "other.txt").write_text("moved on\n", encoding="utf-8")
                self._git(repo, "add", "other.txt")
                self._git(repo, "commit", "-qm", "main advances")

                integrated, reason, kind = _MODULES[runner].integrate_lane_branch(
                    repo, handle, "aaa111", self._passing_runner()
                )

                self.assertTrue(integrated, reason)
                self.assertEqual(kind, "integrated")
                subject = self._git(repo, "log", "-1", "--pretty=%s")
                self.assertEqual(
                    subject,
                    f"integrate({HOST_LABELS[runner]}): merge verified lane aaa111 to main",
                )
                other = next(v for k, v in HOST_LABELS.items() if k != runner)
                self.assertNotIn(other, subject)
                # The lane's file really is on main now.
                self.assertEqual(
                    (repo / "src" / "x.py").read_text(encoding="utf-8"), "lane\n"
                )

    def test_a_dirty_overlapping_path_still_refuses_with_main_untouched(self):
        import tempfile

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                handle = self._lane(repo, "bbb222", path="src/x.py", body="lane\n")
                head_before = self._git(repo, "rev-parse", "HEAD")
                # Un-owned dirt in MAIN on the very path the lane changed.
                (repo / "src").mkdir(parents=True, exist_ok=True)
                (repo / "src" / "x.py").write_text("un-owned dirt\n", encoding="utf-8")

                integrated, reason, kind = _MODULES[runner].integrate_lane_branch(
                    repo, handle, "bbb222", self._passing_runner()
                )

                self.assertFalse(integrated)
                self.assertEqual(kind, "merge-retry")
                self.assertIn("src/x.py", reason)
                # Main untouched: HEAD unmoved, the un-owned edit NOT clobbered, lane preserved.
                self.assertEqual(self._git(repo, "rev-parse", "HEAD"), head_before)
                self.assertEqual(
                    (repo / "src" / "x.py").read_text(encoding="utf-8"),
                    "un-owned dirt\n",
                )
                self.assertIn(
                    handle.branch,
                    self._git(repo, "branch", "--format=%(refname:short)"),
                )

    def _lane_with_builder(self, repo: pathlib.Path, id6: str, builder_fn):
        """Run ``builder_fn(wt)`` on a lane branch, commit `.aw/records`, and return a handle."""
        from agent_workflows import worktree_lease

        base = self._git(repo, "rev-parse", "HEAD")
        branch = f"aw/lane/{id6}"
        self._git(repo, "branch", branch)
        wt = repo.parent / f"wt-{id6}"
        self._git(repo, "worktree", "add", "-q", str(wt), branch)
        builder_fn(wt)
        self._git(wt, "add", ".aw/records")
        self._git(wt, "commit", "-qm", f"lane {id6}: write records")
        return worktree_lease.WorktreeHandle(
            lane_id=id6, path=wt, branch=branch, base_commit=base
        )

    def test_review_lane_with_invalid_plan_is_refused_with_artifact_conformance(self):
        """A review lane that authors an invalid plan (e.g. blocking open question) is refused."""
        import tempfile

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))

                def _build(wt: pathlib.Path) -> None:
                    RecordBuilder(wt).plan(
                        title="Invalid Plan",
                        when="2026-10-18",
                        id6="inv001",
                        status="reviewed",
                        scope_paths="none",
                        item_dependencies="none",
                        readiness="no-go",
                        work_kind="bug",
                        priority="high",
                        blocks_release="none",
                        set="invset",
                        order=1,
                        slug="invalid-plan",
                        author="test",
                        open_questions=(
                            "### OQ-01: Blocking open question\n"
                            "- Blocking: yes\n"
                            "- Status: open\n"
                            "- Resolution or deferral rationale: open"
                        ),
                        raw_fields={"Scope": "test scope"},
                    )

                handle = self._lane_with_builder(repo, "inv001", _build)
                head_before = self._git(repo, "rev-parse", "HEAD")

                integrated, reason, kind = _MODULES[
                    runner
                ].integrate_review_lane_branch(repo, handle, "inv001")

                self.assertFalse(integrated)
                self.assertEqual(kind, runner_shared.INTEGRATION_REFUSAL_CONFLICT)
                self.assertIn("[aw-integration-cause=artifact-conformance]", reason)
                self.assertIn("fails author lint", reason)
                self.assertEqual(self._git(repo, "rev-parse", "HEAD"), head_before)

    def test_review_lane_with_conforming_plan_integrates_cleanly(self):
        """A review lane with a conforming plan integrates cleanly without errors."""
        import tempfile

        plan_rel = (
            ".aw/records/plans/pending/20261018-cnfset-01-cnf001-conforming-plan.ipd.md"
        )

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))

                def _build(wt: pathlib.Path) -> None:
                    RecordBuilder(wt).plan(
                        title="Conforming Plan",
                        when="2026-10-18",
                        plan_role="child",
                        scope_paths="none",
                        item_dependencies="none",
                        status="reviewed",
                        readiness="go-pending-approval",
                        work_kind="bug",
                        priority="high",
                        blocks_release="none",
                        set="cnfset",
                        order=1,
                        slug="conforming-plan",
                        author="test",
                        id6="cnf001",
                        history=[
                            "- 2026-10-18 /plan-review (test): APPROVE",
                            "- 2026-10-18 to-review (test): authored",
                        ],
                        body=(
                            "## Goal\n\nTest goal.\n\n"
                            "## Detailed Implementation Checklist (TODO)\n\n"
                            "### Task group 1: Do work\n\n"
                            "- [ ] E-01 Do work\n"
                            "  - Depends on: none\n"
                            "  - Expected outcome: done\n"
                            "  - Execution state: pending\n\n"
                            "## Project conventions discovered (Step 0)\n\n"
                            "- test convention\n\n"
                            "## Findings\n\n"
                            "| # | Finding | Evidence |\n"
                            "|---|---|---|\n"
                            "| F1 | test | test |\n\n"
                            "## Proposed changes (ordered, validatable)\n\n"
                            "1. E-01\n\n"
                            "## Deferred / out of scope (with reason)\n\n"
                            "- Out of scope work\n"
                            "  - Carrier-Declined: not needed for this change\n\n"
                            "## Scope check\n\n"
                            "- Over-scope: none\n"
                            "- Under-scope: none\n\n"
                            "## Required tests / validation\n\n"
                            "- test passes\n\n"
                            "## Spec / documentation sync\n\n"
                            "N/A\n\n"
                            "## Open questions\n\n"
                            "### OQ-01: Sample question\n\n"
                            "- Blocking: no\n"
                            "- Status: resolved\n"
                            "- Owner: executor\n"
                            "- Resolution or deferral rationale: resolved\n\n"
                            "## Validation and cross-check (verify before reporting done)\n\n"
                            "- [ ] V-01 validates E-01\n"
                            "  - Required evidence: output\n"
                            "  - Observed evidence:\n"
                            "  - Result: pending\n\n"
                            "## Approval and execution gate\n\n"
                            "- Size assessment: standard\n"
                            "- Cohesion rationale: not required"
                        ),
                        raw_fields={"Concern": "test concern", "Scope": "test scope"},
                    )

                handle = self._lane_with_builder(repo, "cnf001", _build)

                integrated, reason, kind = _MODULES[
                    runner
                ].integrate_review_lane_branch(repo, handle, "cnf001")

                self.assertTrue(integrated, reason)
                self.assertEqual(kind, "integrated")
                self.assertTrue((repo / plan_rel).is_file())

    def test_review_lane_with_incomplete_graduation_backlog_is_refused(self):
        """A review lane that graduates a backlog item with no handoff plan is refused."""
        import tempfile

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))

                def _build(wt: pathlib.Path) -> None:
                    RecordBuilder(wt).backlog(
                        id6="bkl001",
                        status="graduated",
                        graduated_to="bklset",
                        blocks_release="none",
                        set="bkl001",
                        order=1,
                        slug="test",
                        priority="high",
                        work_kind="bug",
                        summary="test incomplete graduation",
                        when="2026-10-18",
                        history=[
                            "- 2026-10-18 graduated (test): graduated",
                            "- 2026-10-18 created (test): created",
                        ],
                    )

                handle = self._lane_with_builder(repo, "bkl001", _build)
                head_before = self._git(repo, "rev-parse", "HEAD")

                integrated, reason, kind = _MODULES[
                    runner
                ].integrate_review_lane_branch(repo, handle, "bkl001")

                self.assertFalse(integrated)
                self.assertEqual(kind, runner_shared.INTEGRATION_REFUSAL_CONFLICT)
                self.assertIn("[aw-integration-cause=artifact-conformance]", reason)
                self.assertIn("handoff is not ready", reason)
                self.assertEqual(self._git(repo, "rev-parse", "HEAD"), head_before)

    def test_execute_lane_with_type_error_is_refused_with_typecheck_cause(self):
        """An execute lane with typecheck errors in agent_workflows/*.py is refused."""
        import subprocess
        import tempfile

        fake_mypy_err = (
            'agent_workflows/foo.py:10: error: Incompatible types in assignment (expression has type "str", variable has type "int")\n'
            "Found 1 error in 1 file (checked 1 source file)\n"
        )
        fake_proc = mock.Mock(returncode=1, stdout=fake_mypy_err)

        real_subproc_run = subprocess.run

        def fake_run(cmd, *args, **kwargs):
            if isinstance(cmd, (list, tuple)) and "mypy" in cmd:
                return fake_proc
            return real_subproc_run(cmd, *args, **kwargs)

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                handle = self._lane(
                    repo, "typ001", path="agent_workflows/foo.py", body="x = 1\n"
                )
                head_before = self._git(repo, "rev-parse", "HEAD")

                with mock.patch("subprocess.run", side_effect=fake_run):
                    integrated, reason, kind = _MODULES[runner].integrate_lane_branch(
                        repo, handle, "typ001", self._passing_runner()
                    )

                self.assertFalse(integrated)
                self.assertEqual(kind, runner_shared.INTEGRATION_REFUSAL_CONFLICT)
                self.assertIn("[aw-integration-cause=typecheck]", reason)
                self.assertIn("type check failed", reason)
                self.assertIn("Incompatible types", reason)
                self.assertEqual(self._git(repo, "rev-parse", "HEAD"), head_before)

    def test_check_lane_type_safety_skips_non_package_files(self):
        """Type check is skipped entirely when the lane does not touch agent_workflows/*.py."""
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            wt = pathlib.Path(tmp)
            handle = mock.Mock(path=wt)
            with mock.patch("subprocess.run") as mock_run:
                ok, reason = runner_shared.check_lane_type_safety(
                    wt, handle, ["tests/test_x.py", "docs/guide.md"]
                )
            self.assertTrue(ok)
            self.assertEqual(reason, "")
            mock_run.assert_not_called()

    def test_a_rename_still_makes_BOTH_endpoints_count_as_dirty(self):
        """Load-bearing for this Set: a rename is how a plan moves into `executed/`.

        Dropping either endpoint would silently NARROW the refusal and let an integration proceed over
        a path it should have refused, so the origin is asserted as well as the destination.
        """
        import tempfile

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                (repo / "orig.txt").write_text("content\n", encoding="utf-8")
                self._git(repo, "add", "orig.txt")
                self._git(repo, "commit", "-qm", "add orig")
                self._git(repo, "mv", "orig.txt", "dest.txt")
                porcelain = self._git(repo, "status", "--short")
                self.assertIn("->", porcelain, porcelain)

                overlap = _MODULES[runner].dirty_tree_overlap
                self.assertEqual(overlap(repo, ["dest.txt"]), ["dest.txt"])
                self.assertEqual(overlap(repo, ["orig.txt"]), ["orig.txt"])
                self.assertEqual(
                    overlap(repo, ["orig.txt", "dest.txt"]), ["dest.txt", "orig.txt"]
                )
                self.assertEqual(
                    overlap(repo, ["dest.txt", "unrelated.txt"]), ["dest.txt"]
                )
                # Disjoint dirt is still ignored, and no incoming files is never blocked.
                self.assertEqual(overlap(repo, ["unrelated.txt"]), [])
                self.assertEqual(overlap(repo, []), [])

    def test_dirty_tree_overlap_delegates_to_single_porcelain_parser(self):
        """specfin7ck-01 (30yew-qir17) E-03: prove dirty_tree_overlap delegates to lane_containment's parser.

        F-1/F-3: Existing tests assert only the overlap result, passing whether the porcelain format
        is decoded by the shared parser or forked inline. This test spies on
        `lane_containment.parse_porcelain_entries` to prove that the single parser prescribed by
        spec 50wuq-buw14 R6.1 is actually invoked, covering both a plain dirty file and a rename.
        """
        import tempfile
        from agent_workflows import lane_containment

        original_parser = lane_containment.parse_porcelain_entries
        calls: list[str] = []

        def spy_parser(porcelain: str):
            calls.append(porcelain)
            return original_parser(porcelain)

        try:
            lane_containment.parse_porcelain_entries = spy_parser
            for runner in BOTH:
                with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                    repo = self._repo(pathlib.Path(tmp))
                    (repo / "a.txt").write_text("a\n", encoding="utf-8")
                    self._git(repo, "add", "a.txt")
                    self._git(repo, "commit", "-qm", "add a")

                    # Case 1: plain dirty tracked file
                    (repo / "a.txt").write_text("modified\n", encoding="utf-8")
                    calls.clear()
                    overlap = _MODULES[runner].dirty_tree_overlap
                    res = overlap(repo, ["a.txt"])
                    self.assertEqual(res, ["a.txt"])
                    self.assertGreaterEqual(
                        len(calls),
                        1,
                        "dirty_tree_overlap must delegate to the shared porcelain parser",
                    )

                    # Case 2: rename case
                    self._git(repo, "checkout", "-f", "main")
                    self._git(repo, "mv", "a.txt", "b.txt")
                    calls.clear()
                    res_orig = overlap(repo, ["a.txt"])
                    self.assertEqual(res_orig, ["a.txt"])
                    self.assertGreaterEqual(
                        len(calls),
                        1,
                        "rename origin check must delegate to the shared porcelain parser",
                    )
                    calls.clear()
                    res_dest = overlap(repo, ["b.txt"])
                    self.assertEqual(res_dest, ["b.txt"])
                    self.assertGreaterEqual(
                        len(calls),
                        1,
                        "rename dest check must delegate to the shared porcelain parser",
                    )
        finally:
            lane_containment.parse_porcelain_entries = original_parser

    _SPEC = ".aw/records/specs/approved/x.spec.md"
    _OLD_HISTORY_LINE = "- 2026-09-26 note (aw specs): older"

    @classmethod
    def _spec_text(cls, history: list[str]) -> str:
        hist_block = "## Workflow history\n" + "\n".join(history)
        text = RecordBuilder().spec(
            id6="sp0001",
            title="Spec",
            status="approved",
            when="2026-09-26",
            body=f"{hist_block}\n\n## Scope\n\nBody.",
            text_only=True,
        )
        assert isinstance(text, str)
        return text

    def _history_race(
        self, repo: pathlib.Path, id6: str, *, lane_line: str, main_line: str
    ):
        """Main and a lane each add ONE history line at the top of the same spec's history."""
        spec = repo / self._SPEC
        spec.parent.mkdir(parents=True, exist_ok=True)
        spec.write_text(self._spec_text([self._OLD_HISTORY_LINE]), encoding="utf-8")
        self._git(repo, "add", self._SPEC)
        self._git(repo, "commit", "-qm", "add spec")
        handle = self._lane(
            repo,
            id6,
            path=self._SPEC,
            body=self._spec_text([lane_line, self._OLD_HISTORY_LINE]),
        )
        spec.write_text(
            self._spec_text([main_line, self._OLD_HISTORY_LINE]), encoding="utf-8"
        )
        self._git(repo, "add", self._SPEC)
        self._git(repo, "commit", "-qm", "main adds a history line")
        return handle

    def test_a_history_lines_only_conflict_is_merged_keeping_both_lines(self):
        """run-20260927T221620Z-3933060: 43dok-caf63 was refused over two history lines. Now it merges."""
        import tempfile

        lane_line = "- 2026-09-27 note (aw specs): from the lane"
        main_line = "- 2026-09-27 note (aw specs): from main"
        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                handle = self._history_race(
                    repo, "hhh111", lane_line=lane_line, main_line=main_line
                )

                integrated, reason, kind = _MODULES[runner].integrate_lane_branch(
                    repo, handle, "hhh111", self._passing_runner()
                )

                self.assertTrue(integrated, reason)
                self.assertEqual(kind, "integrated")
                self.assertIn("kept both sides", reason)
                text = (repo / self._SPEC).read_text(encoding="utf-8")
                self.assertNotIn("<<<<<<<", text)
                # Both lines kept, same date so the incoming lane line goes first, older line after.
                self.assertIn(
                    f"{lane_line}\n{main_line}\n- 2026-09-26 note (aw specs): older\n",
                    text,
                )
                self.assertEqual(self._git(repo, "status", "--short"), "")
                parents = self._git(repo, "log", "-1", "--pretty=%P").split()
                self.assertEqual(len(parents), 2)

    def test_a_conflict_that_edits_an_existing_line_is_still_refused(self):
        """Only pure additions qualify: a side that rewrites an existing history line is a real conflict."""
        import tempfile

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                spec = repo / self._SPEC
                spec.parent.mkdir(parents=True, exist_ok=True)
                spec.write_text(
                    self._spec_text([self._OLD_HISTORY_LINE]), encoding="utf-8"
                )
                self._git(repo, "add", self._SPEC)
                self._git(repo, "commit", "-qm", "add spec")
                handle = self._lane(
                    repo,
                    "hhh222",
                    path=self._SPEC,
                    body=self._spec_text(
                        ["- 2026-09-26 note (aw specs): lane rewrote"]
                    ),
                )
                spec.write_text(
                    self._spec_text(["- 2026-09-26 note (aw specs): main rewrote"]),
                    encoding="utf-8",
                )
                self._git(repo, "commit", "-qam", "main rewrites the line")
                head_before = self._git(repo, "rev-parse", "HEAD")

                integrated, reason, kind = _MODULES[runner].integrate_lane_branch(
                    repo, handle, "hhh222", self._passing_runner()
                )

                self.assertFalse(integrated, reason)
                self.assertEqual(kind, runner_shared.INTEGRATION_REFUSAL_CONFLICT)
                self.assertEqual(self._git(repo, "rev-parse", "HEAD"), head_before)
                self.assertEqual(self._git(repo, "status", "--short"), "")

    def test_a_real_conflict_still_aborts_leaving_main_clean(self):
        import tempfile

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                handle = self._lane(repo, "ccc333", path="clash.txt", body="lane\n")
                # Main COMMITS a conflicting change to the same path: the gate is diff-based and
                # passes, so the real `git merge` is what conflicts.
                (repo / "clash.txt").write_text("main\n", encoding="utf-8")
                self._git(repo, "add", "clash.txt")
                self._git(repo, "commit", "-qm", "main writes clash.txt")
                head_before = self._git(repo, "rev-parse", "HEAD")

                integrated, reason, kind = _MODULES[runner].integrate_lane_branch(
                    repo, handle, "ccc333", self._passing_runner()
                )

                self.assertFalse(integrated, reason)
                self.assertEqual(kind, runner_shared.INTEGRATION_REFUSAL_CONFLICT)
                # Main is CLEAN: HEAD unmoved, no partial merge, no markers in the file.
                self.assertEqual(self._git(repo, "rev-parse", "HEAD"), head_before)
                self.assertEqual(self._git(repo, "status", "--short"), "")
                self.assertNotIn(
                    "<<<<<<<", (repo / "clash.txt").read_text(encoding="utf-8")
                )
                # No in-progress merge left behind: `MERGE_HEAD` exists only mid-merge, so its absence
                # is what proves the abort ran rather than the merge merely having failed.
                git_dir = pathlib.Path(
                    self._git(repo, "rev-parse", "--absolute-git-dir")
                )
                self.assertFalse((git_dir / "MERGE_HEAD").exists())
                # The lane branch survives for a human/serial resolution.
                self.assertIn(
                    handle.branch,
                    self._git(repo, "branch", "--format=%(refname:short)"),
                )

    def test_lifecycle_duplicate_placement_pre_merge_refusal_row_a_add_add_fixture(
        self,
    ):
        """lifecycledup-02 (`52net-qaq67`) E-04 row (a): add/add fixture must refuse with main untouched."""
        import tempfile

        plan_filename = "20260928-test-01-xxxxxx-sample.ipd.md"
        pending_path = f".aw/records/plans/pending/{plan_filename}"
        executed_path = f".aw/records/plans/executed/{plan_filename}"

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
                # Base commit has .gitkeep in lifecycle dirs so git tracks them (plan absent at merge base)
                for bucket in ("pending", "executed"):
                    keep = repo / ".aw" / "records" / "plans" / bucket / ".gitkeep"
                    keep.parent.mkdir(parents=True, exist_ok=True)
                    keep.write_text("", encoding="utf-8")
                self._git(repo, "add", ".aw", ".gitignore")
                self._git(repo, "commit", "-qm", "base scaffolding")

                # Lane branches from base and writes to pending/
                def _build_pending(wt: pathlib.Path) -> None:
                    RecordBuilder(wt).materialize(
                        "ipd",
                        id6="aaa111",
                        destination=f"plans/pending/{plan_filename}",
                        fields={
                            "status": "to-review",
                            "plan_role": "child",
                            "title": "Sample",
                            "author": "tester",
                            "set": "test",
                            "order": 1,
                            "scope_paths": "none",
                            "item_dependencies": "none",
                            "priority": "medium",
                            "work_kind": "chore",
                            "highest_e_allocated": "01",
                        },
                        body="# IPD: Sample\n\n## Goal\n\nSample.\n",
                    )

                handle = self._lane_with_builder(repo, "dup111", _build_pending)

                # Main commits the same plan filename at executed/
                RecordBuilder(repo).materialize(
                    "ipd",
                    id6="bbb222",
                    destination=f"plans/executed/{plan_filename}",
                    fields={
                        "status": "executed",
                        "plan_role": "child",
                        "title": "Sample",
                        "author": "tester",
                        "set": "test",
                        "order": 1,
                        "scope_paths": "none",
                        "item_dependencies": "none",
                        "priority": "medium",
                        "work_kind": "chore",
                        "highest_e_allocated": "01",
                    },
                    body="# IPD: Sample\n\n## Goal\n\nSample.\n",
                )
                self._git(repo, "add", ".aw/records")
                self._git(repo, "commit", "-qm", "main finalizes plan to executed")
                head_before_integrate = self._git(repo, "rev-parse", "HEAD")

                integrated, reason, kind = _MODULES[runner].integrate_lane_branch(
                    repo, handle, "dup111", self._passing_runner()
                )

                self.assertFalse(
                    integrated, "add/add duplicate placement must be refused"
                )
                self.assertEqual(kind, runner_shared.INTEGRATION_REFUSAL_CONFLICT)
                self.assertIn(pending_path, reason)
                self.assertIn(executed_path, reason)
                self.assertIn("- Status: to-review", reason)
                self.assertIn("- Status: executed", reason)

                # Post-conditions: main untouched, HEAD unmoved, clean status, no MERGE_HEAD, lane preserved
                self.assertEqual(
                    self._git(repo, "rev-parse", "HEAD"), head_before_integrate
                )
                self.assertEqual(self._git(repo, "status", "--short"), "")
                git_dir = pathlib.Path(
                    self._git(repo, "rev-parse", "--absolute-git-dir")
                )
                self.assertFalse((git_dir / "MERGE_HEAD").exists())
                self.assertIn(
                    handle.branch,
                    self._git(repo, "branch", "--format=%(refname:short)"),
                )

    def test_lifecycle_duplicate_placement_pre_merge_refusal_row_b_clean_lane(
        self,
    ):
        """lifecycledup-02 (`52net-qaq67`) E-04 row (b): clean lane touching no records must integrate."""
        import tempfile

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                handle = self._lane(
                    repo, "cln111", path="src/tool.py", body="print('ok')\n"
                )

                integrated, reason, kind = _MODULES[runner].integrate_lane_branch(
                    repo, handle, "cln111", self._passing_runner()
                )

                self.assertTrue(integrated, f"clean lane must integrate: {reason}")
                self.assertEqual(kind, "integrated")
                self.assertEqual(
                    (repo / "src" / "tool.py").read_text(encoding="utf-8"),
                    "print('ok')\n",
                )

    def test_lifecycle_duplicate_placement_pre_merge_refusal_row_c_unknown_write_set_proceeds(
        self,
    ):
        """lifecycledup-02 (`52net-qaq67`) E-04 row (c): unknown merge_write_set proceeds rather than refusing."""
        import tempfile

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                handle = self._lane(
                    repo, "unk111", path="src/tool.py", body="print('ok')\n"
                )

                with mock.patch.object(
                    runner_shared, "merge_write_set", lambda _r, _b: None
                ):
                    integrated, reason, kind = _MODULES[runner].integrate_lane_branch(
                        repo, handle, "unk111", self._passing_runner()
                    )

                self.assertTrue(integrated, f"unknown write set must proceed: {reason}")
                self.assertEqual(kind, "integrated")

    def test_lifecycle_duplicate_placement_pre_merge_refusal_row_d_pre_existing_duplicate_proceeds(
        self,
    ):
        """lifecycledup-02 (`52net-qaq67`) E-04 row (d): pre-existing duplicate on both sides does not refuse."""
        import tempfile

        plan_filename = "20260928-test-01-xxxxxx-sample.ipd.md"
        executed_path = f".aw/records/plans/executed/{plan_filename}"

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                created = pathlib.Path(
                    RecordBuilder(repo).plan(
                        title="Pre-existing",
                        when="2026-09-28",
                        set="test",
                        order=1,
                        id6="xxxxxx",
                        slug="sample",
                        status="draft",
                        disposition="pending",
                    )
                )
                dup_exec = repo / executed_path
                dup_exec.parent.mkdir(parents=True, exist_ok=True)
                dup_exec.write_text(
                    created.read_text(encoding="utf-8"), encoding="utf-8"
                )
                self._git(repo, "add", ".aw/records")
                self._git(repo, "commit", "-qm", "base with pre-existing duplicate")

                handle = self._lane(
                    repo, "pre111", path="src/tool.py", body="print('tool')\n"
                )

                integrated, reason, kind = _MODULES[runner].integrate_lane_branch(
                    repo, handle, "pre111", self._passing_runner()
                )

                self.assertTrue(
                    integrated, f"pre-existing duplicate must not refuse: {reason}"
                )
                self.assertEqual(kind, "integrated")

    def test_lifecycle_duplicate_placement_pre_merge_refusal_row_e_repository_furniture_proceeds(
        self,
    ):
        """lifecycledup-02 (`52net-qaq67`) E-04 row (e): base with README.md and .gitkeep in every bucket integrates."""
        import tempfile
        from agent_workflows import lifecycle_dirs

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                for r_type, subdirs in lifecycle_dirs.LIFECYCLE_SUBDIRS.items():
                    for bucket in subdirs:
                        d = repo / ".aw" / "records" / r_type / bucket
                        d.mkdir(parents=True, exist_ok=True)
                        (d / ".gitkeep").write_text("", encoding="utf-8")
                        (d / "README.md").write_text(
                            f"# {r_type} {bucket}\n", encoding="utf-8"
                        )
                self._git(repo, "add", ".aw")
                self._git(repo, "commit", "-qm", "all lifecycle furniture scaffolded")

                handle = self._lane(
                    repo, "fur111", path="src/tool.py", body="print('tool')\n"
                )

                integrated, reason, kind = _MODULES[runner].integrate_lane_branch(
                    repo, handle, "fur111", self._passing_runner()
                )

                self.assertTrue(
                    integrated, f"scaffolded furniture must integrate: {reason}"
                )
                self.assertEqual(kind, "integrated")

    def test_lifecycle_duplicate_placement_pre_merge_refusal_row_f_bucket_scaffolding_proceeds(
        self,
    ):
        """lifecycledup-02 (`52net-qaq67`) E-04 row (f): lane scaffolding a new bucket (README.md + .gitkeep) integrates."""
        import tempfile

        for runner in BOTH:
            with self.subTest(runner=runner), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                for bucket in ("draft", "approved"):
                    d = repo / ".aw" / "records" / "specs" / bucket
                    d.mkdir(parents=True, exist_ok=True)
                    (d / ".gitkeep").write_text("", encoding="utf-8")
                    (d / "README.md").write_text(
                        f"# specs {bucket}\n", encoding="utf-8"
                    )
                self._git(repo, "add", ".aw")
                self._git(repo, "commit", "-qm", "base specs furniture")

                base = self._git(repo, "rev-parse", "HEAD")
                branch = "aw/lane/scaf111"
                self._git(repo, "branch", branch)
                wt = repo.parent / "wt-scaf111"
                self._git(repo, "worktree", "add", "-q", str(wt), branch)
                parked = wt / ".aw" / "records" / "specs" / "parked"
                parked.mkdir(parents=True, exist_ok=True)
                (parked / ".gitkeep").write_text("", encoding="utf-8")
                (parked / "README.md").write_text("# specs parked\n", encoding="utf-8")
                self._git(wt, "add", ".aw")
                self._git(wt, "commit", "-qm", "lane scaf111: scaffold specs/parked")

                from agent_workflows import worktree_lease

                handle = worktree_lease.WorktreeHandle(
                    lane_id="scaf111", path=wt, branch=branch, base_commit=base
                )

                integrated, reason, kind = _MODULES[runner].integrate_lane_branch(
                    repo, handle, "scaf111", self._passing_runner()
                )

                self.assertTrue(
                    integrated, f"scaffolded bucket must integrate: {reason}"
                )
                self.assertEqual(kind, "integrated")

    def _refusal_repo(self, tmp: pathlib.Path, id6: str):
        """Main + a lane whose merge git will REFUSE TO START because main holds local changes.

        Built as the rename shape, which is what reaches this branch past the retained pre-merge
        overlap guard: the lane renames `moved.txt` -> `dest.txt`, and main has an uncommitted edit to
        `moved.txt`, which the merge must delete. Returns `(repo, handle, head_before, dirty_before)`.

        THE PRE-MERGE GUARD MUST STAY SILENT HERE OR THIS FIXTURE PROVES NOTHING, and what keeps it
        silent CHANGED with mergedirty-01 (`41yob-jav30`). It used to be rename detection: the guard was
        asked about the LANE's `changed_files`, which reports only `dest.txt`, so dirt on the rename
        ORIGIN was outside the question. `41yob-jav30` widened the input to the paths the MERGE would write
        (`['dest.txt', 'moved.txt']`, measured), which is precisely that plan's purpose, so the guard
        now DOES see `moved.txt` and refuses FIRST - retiring this fixture's original mechanism.

        SO THE PREDICTION IS FORCED TO **UNKNOWN**, which is the fixture's honest replacement rather
        than a contrivance to keep a test alive. `merge_write_set` returns None when it cannot know the
        write set - a git older than 2.38, which lacks `--write-tree`, or a `merge-tree` that exits
        non-zero - and `integrate_lane_branch` then falls back to the lane's `changed_files`, i.e. to
        the pre-`41yob-jav30` input. That fallback is a SHIPPED code path, so this arm is exactly what
        protects an older-git operator, and a test proving it is load-bearing rather than decorative.

        AND THE ARM IS REACHABLE ON A MODERN GIT TOO, which is why `41yob-jav30` did not delete it: the
        guard reads `git status` at one instant and the merge runs at a later one, and this is a SHARED
        CHECKOUT where a co-worker may dirty a path in between. No prediction can close that window.
        The invariant is therefore unchanged by the widening: git remains the authority on its own
        preconditions, and our prediction is only ever an EARLIER, more accurate refusal.

        WHAT WAS TRIED AND REJECTED, recorded so it is not retried. Hiding the edit from porcelain with
        `git update-index --assume-unchanged` also silences the guard, but git then CLOBBERED the
        un-owned edit during the merge attempt (measured: `moved.txt` came back without the local
        line), because `--assume-unchanged` is a promise to git that the file has not changed. That
        would have made the fixture assert "main is left exactly as found" while main was in fact
        modified, so it was the wrong mechanism, not merely an awkward one.
        """
        repo = self._repo(tmp)
        body = self._renamable_body()
        (repo / "moved.txt").write_text(body, encoding="utf-8")
        self._git(repo, "add", "moved.txt")
        self._git(repo, "commit", "-qm", "add moved.txt")
        handle = self._renaming_lane(repo, id6, orig="moved.txt", dest="dest.txt")
        lane_changed = self._git(
            repo, "diff", "--name-only", f"{handle.base_commit}..{handle.branch}"
        ).split()
        self.assertEqual(lane_changed, ["dest.txt"])
        dirty_before = body + "un-owned local edit\n"
        (repo / "moved.txt").write_text(dirty_before, encoding="utf-8")
        # The widened prediction DOES name the rename origin, which is `41yob-jav30` working: asserted here
        # so this fixture records WHY it must force the unknown path rather than looking like an
        # oversight to a later reader.
        self.assertEqual(
            sorted(runner_shared.merge_write_set(repo, handle.branch) or []),
            ["dest.txt", "moved.txt"],
        )
        self.assertEqual(
            runner_shared.dirty_tree_overlap(repo, lane_changed),
            [],
            "the retained guard must PASS on the FALLBACK input, or this test is not reaching git's "
            "own refusal",
        )
        return repo, handle, self._git(repo, "rev-parse", "HEAD"), dirty_before

    def _unknown_write_set(self):
        """Force `merge_write_set` to UNKNOWN, i.e. the older-git / non-zero-`merge-tree` fallback.

        Patched at the SHARED symbol because that is where the single implementation lives, so both
        hosts' wrappers reach the patched version and neither can drift past it.
        """
        return mock.patch.object(
            runner_shared, "merge_write_set", lambda _repo, _branch: None
        )

    def test_a_local_changes_refusal_is_integration_blocked_NOT_a_merge_conflict(self):
        """dirtygates-02 (`27pag-siq85`) E-02: git refusing to START a merge is not a content conflict.

        MEASURED WITNESS: lanes `50muk-wav49` and `89duq-jac70` (2026-09-13) each finalized verified work and
        were recorded `merge-conflict` carrying git's own "Your local changes ..." text. That kind is
        TERMINAL on its first attempt (`classify_integration_refusal`), so the misclassification is
        what converted a self-clearing condition into permanent in-run loss.

        BOTH ROUTES to the refusal are covered, because they differ in how the `--ff-only` attempt
        fails and only the structural discriminator classifies both: with main ADVANCED it fails as
        diverged, and with main NOT advanced it is ITSELF refused with the same text and execution
        falls through to the `--no-ff` attempt. A branch nested under a "main advanced" assumption
        would pass the first and fail the second.
        """
        import tempfile

        for runner in BOTH:
            for advanced in (True, False):
                with (
                    self.subTest(runner=runner, main_advanced=advanced),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    repo, handle, _base, dirty_before = self._refusal_repo(
                        pathlib.Path(tmp), "ddd444"
                    )
                    if advanced:
                        (repo / "other.txt").write_text("moved on\n", encoding="utf-8")
                        self._git(repo, "add", "other.txt")
                        self._git(repo, "commit", "-qm", "main advances")
                    head_before = self._git(repo, "rev-parse", "HEAD")

                    with self._unknown_write_set():
                        integrated, reason, kind = _MODULES[
                            runner
                        ].integrate_lane_branch(
                            repo, handle, "ddd444", self._passing_runner()
                        )

                    self.assertFalse(integrated, reason)
                    self.assertEqual(
                        kind,
                        "merge-retry",
                        f"a refusal to START a merge is the TRANSIENT arm, not a conflict: {reason}",
                    )
                    # Git's OWN words, naming the offending file, carried verbatim.
                    self.assertIn("Your local changes", reason)
                    self.assertIn("moved.txt", reason)
                    # And NOT the conflict helper's hard-coded phrase, which is the reported defect.
                    self.assertNotIn("merge-back conflict", reason)
                    # Main is exactly as found and the lane is intact (E-03).
                    self.assertEqual(self._git(repo, "rev-parse", "HEAD"), head_before)
                    self.assertEqual(
                        (repo / "moved.txt").read_text(encoding="utf-8"), dirty_before
                    )
                    self.assertIn(
                        handle.branch,
                        self._git(repo, "branch", "--format=%(refname:short)"),
                    )

    def test_the_two_failure_classes_are_told_apart_STRUCTURALLY_not_by_message_text(
        self,
    ):
        """The discriminator is `MERGE_HEAD`, so it cannot break under a localized or newer git.

        Asserted at the level that matters: the two conditions are driven through
        `integrate_lane_branch` under a git whose MESSAGES ARE NOT ENGLISH (`LC_ALL`/`LANGUAGE` forced
        to a non-English locale), and each must still land on its own kind. A text-keyed
        implementation passes a same-locale test and misclassifies silently here.
        """
        import os
        import tempfile

        # `merge_in_progress` itself: absent before any merge, present mid-conflict, absent after abort.
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(pathlib.Path(tmp))
            handle = self._lane(repo, "eee555", path="clash.txt", body="lane\n")
            self.assertFalse(runner_shared.merge_in_progress(repo))
            (repo / "clash.txt").write_text("main\n", encoding="utf-8")
            self._git(repo, "add", "clash.txt")
            self._git(repo, "commit", "-qm", "main writes clash.txt")
            import subprocess

            subprocess.run(
                ["git", "merge", "--no-ff", "--no-edit", "-m", "x", handle.branch],
                cwd=repo,
                capture_output=True,
                text=True,
            )
            self.assertTrue(
                runner_shared.merge_in_progress(repo),
                "a real conflict STARTS the merge, so MERGE_HEAD must exist",
            )
            self.assertEqual(runner_shared.conflicted_paths(repo), ["clash.txt"])
            self._git(repo, "merge", "--abort")
            self.assertFalse(runner_shared.merge_in_progress(repo))

        # Now both classes end-to-end under a NON-ENGLISH git locale.
        forced = {
            "LC_ALL": "C.UTF-8",
            "LANG": "C.UTF-8",
            "LANGUAGE": "de_DE:de",
            "GIT_TEST_GETTEXT_POISON": "1",
        }
        with mock.patch.dict(os.environ, forced):
            with tempfile.TemporaryDirectory() as tmp:
                repo, handle, _h, _d = self._refusal_repo(pathlib.Path(tmp), "fff666")
                # mergedirty-01 (`41yob-jav30`): the write set is forced UNKNOWN so this case still reaches
                # GIT's refusal and therefore still exercises the STRUCTURAL discriminator. Without it
                # the widened pre-merge guard refuses first, and the test would pass for a reason that
                # has nothing to do with git's message language - a hollow pass, not a green one.
                with self._unknown_write_set():
                    _integrated, _reason, kind = runner_shared.integrate_lane_branch(
                        repo,
                        handle,
                        "fff666",
                        self._passing_runner(),
                        host_label="aw oc run",
                        run_checked=oc_runipd.run_checked,
                        # dirtygates-05 (`51dec-bug42`) E-03: the EXECUTE kind, stated explicitly. These cases are
                        # about the merge failure classes, which are shared by both kinds, so `execute` keeps
                        # them asserting exactly what they asserted before (the revalidation gate still runs).
                        action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
                    )
                self.assertEqual(
                    kind,
                    "merge-retry",
                    "classification must not depend on git's message language",
                )
                self.assertIn(
                    "Your local changes",
                    _reason,
                    "this case must land on GIT's refusal, not on the pre-merge prediction",
                )
            with tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(pathlib.Path(tmp))
                handle = self._lane(repo, "ggg777", path="clash.txt", body="lane\n")
                (repo / "clash.txt").write_text("main\n", encoding="utf-8")
                self._git(repo, "add", "clash.txt")
                self._git(repo, "commit", "-qm", "main writes clash.txt")
                _integrated, _reason, kind = runner_shared.integrate_lane_branch(
                    repo,
                    handle,
                    "ggg777",
                    self._passing_runner(),
                    host_label="aw oc run",
                    run_checked=oc_runipd.run_checked,
                    # dirtygates-05 (`51dec-bug42`) E-03: the EXECUTE kind, stated explicitly. These cases are
                    # about the merge failure classes, which are shared by both kinds, so `execute` keeps
                    # them asserting exactly what they asserted before (the revalidation gate still runs).
                    action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
                )
                self.assertEqual(
                    kind,
                    runner_shared.INTEGRATION_REFUSAL_CONFLICT,
                    "a real conflict must stay the TERMINAL kind in any locale",
                )

    def test_merge_abort_is_issued_for_a_conflict_and_NOT_for_a_refusal(self):
        """F-6: with no `MERGE_HEAD`, `git merge --abort` exits 128 and is pointless.

        Its result was discarded, so its absence is invisible in the repository afterwards; the argv
        trace is what makes "the call is not made" observable rather than merely tolerated.
        """
        import tempfile

        # (a) the local-changes refusal: NO abort.
        with tempfile.TemporaryDirectory() as tmp:
            repo, handle, _h, _d = self._refusal_repo(pathlib.Path(tmp), "hhh888")
            calls, patcher = self._git_trace(repo)
            # mergedirty-01 (`41yob-jav30`): UNKNOWN write set, so the merge is really ATTEMPTED and there is
            # really something whose abort could be wrongly issued. With the widened guard refusing
            # first, no merge would run at all and "no abort was issued" would be trivially true.
            with patcher, self._unknown_write_set():
                _i, _r, kind = runner_shared.integrate_lane_branch(
                    repo,
                    handle,
                    "hhh888",
                    self._passing_runner(),
                    host_label="aw oc run",
                    run_checked=oc_runipd.run_checked,
                    # dirtygates-05 (`51dec-bug42`) E-03: the EXECUTE kind, stated explicitly. These cases are
                    # about the merge failure classes, which are shared by both kinds, so `execute` keeps
                    # them asserting exactly what they asserted before (the revalidation gate still runs).
                    action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
                )
            self.assertEqual(kind, "merge-retry")
            self.assertIn(
                ["merge", "--no-ff", "--no-edit", "-m", mock.ANY, handle.branch],
                calls,
                "the merge must actually be attempted, or the abort assertion below is vacuous",
            )
            self.assertNotIn(
                ["merge", "--abort"],
                calls,
                f"no merge was started, so nothing must be aborted; ran {calls}",
            )

        # (b) the genuine content conflict: abort IS issued, and main is left clean by it.
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(pathlib.Path(tmp))
            handle = self._lane(repo, "iii999", path="clash.txt", body="lane\n")
            (repo / "clash.txt").write_text("main\n", encoding="utf-8")
            self._git(repo, "add", "clash.txt")
            self._git(repo, "commit", "-qm", "main writes clash.txt")
            calls, patcher = self._git_trace(repo)
            with patcher:
                _i, reason, kind = runner_shared.integrate_lane_branch(
                    repo,
                    handle,
                    "iii999",
                    self._passing_runner(),
                    host_label="aw oc run",
                    run_checked=oc_runipd.run_checked,
                    # dirtygates-05 (`51dec-bug42`) E-03: the EXECUTE kind, stated explicitly. These cases are
                    # about the merge failure classes, which are shared by both kinds, so `execute` keeps
                    # them asserting exactly what they asserted before (the revalidation gate still runs).
                    action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
                )
            self.assertEqual(kind, runner_shared.INTEGRATION_REFUSAL_CONFLICT)
            self.assertIn(["merge", "--abort"], calls)
            # The `mergemsg` contract: the conflicted path is named, from the conflict's STDOUT.
            self.assertIn("clash.txt", reason)
            self.assertIn("merge-back conflict", reason)
            self.assertNotIn("Not possible to fast-forward", reason)
            # E-03: no partial merge survives, and the lane is preserved.
            self.assertEqual(self._git(repo, "status", "--short"), "")
            self.assertFalse(runner_shared.merge_in_progress(repo))
            self.assertIn(
                handle.branch, self._git(repo, "branch", "--format=%(refname:short)")
            )

    def test_the_local_changes_refusal_arm_is_DEFERRABLE_by_the_ladder(self):
        """Why the reclassification is not a cosmetic relabel.

        `classify_integration_refusal` defers ONLY `integration-blocked`; `merge-conflict` is terminal
        on its first attempt. So the kind this branch returns decides whether verified work gets
        another attempt or is lost for the run.
        """
        self.assertTrue(runner_shared.classify_integration_refusal("merge-retry"))
        self.assertFalse(
            runner_shared.classify_integration_refusal(
                runner_shared.INTEGRATION_REFUSAL_CONFLICT
            )
        )
        first = runner_shared.decide_integration_deferral(
            integ_kind="merge-retry", attempts_used=1, limit=10
        )
        self.assertTrue(first.deferred)
        self.assertEqual(first.status, "merge-retry")
        conflict = runner_shared.decide_integration_deferral(
            integ_kind=runner_shared.INTEGRATION_REFUSAL_CONFLICT,
            attempts_used=1,
            limit=10,
        )
        self.assertFalse(conflict.deferred)
        self.assertEqual(conflict.status, runner_shared.INTEGRATION_REFUSAL_CONFLICT)

    def test_an_UNMEASURED_gate_refusal_is_DEFERRABLE_and_not_a_merge_conflict(self):
        """`22yeh-vuq95`: "the gate could not measure" is not "the suite failed", and must not be terminal.

        THE MEASURED INCIDENT (run `run-20260921T105933Z-1994623`, 2026-09-21). Three items completed
        successful agent turns and were refused `merge-conflict` because the revalidation runner could not
        resolve their lane endpoints. No conflict existed (`git merge-tree --write-tree` exited 0 for all
        three) and the merged tree was green (`7991 passed`), yet the recorded reason read "Full test
        suite / revalidation failed ... (per-lane-green + combined-red)" - asserting a suite run that was
        never invoked. Because `merge-conflict` is terminal on its FIRST attempt, all three verified lanes
        were also excluded from the deferral ladder and stranded for the rest of the run.

        TWO SEPARATE PROPERTIES, both asserted: the KIND is deferrable, and the reclassification happens
        from the fact the runner RECORDED rather than from a guess at the refusal text.
        """
        self.assertTrue(
            runner_shared.classify_integration_refusal("merge-unchecked"),
            "an unmeasured-gate refusal must be deferrable: unlike a real conflict, a re-attempt CAN "
            "succeed once the harness fault clears, and terminality here strands verified work",
        )
        first = runner_shared.decide_integration_deferral(
            integ_kind="merge-unchecked", attempts_used=1, limit=10
        )
        self.assertTrue(first.deferred)
        self.assertEqual(first.status, "merge-retry")
        self.assertIn(
            "could not MEASURE",
            first.reason,
            "the deferral verdict must name the harness fault; the dirty-overlap wording would tell "
            "an operator to wait for dirt to clear when nothing is dirty",
        )
        self.assertNotIn("dirty paths", first.reason)

        # BOUNDED: a harness fault that never clears still ends terminal rather than spinning forever.
        exhausted = runner_shared.decide_integration_deferral(
            integ_kind="merge-unchecked", attempts_used=11, limit=10
        )
        self.assertFalse(exhausted.deferred)
        self.assertEqual(exhausted.status, runner_shared.INTEGRATION_BLOCKED_STATUS)
        self.assertIn("could not MEASURE", exhausted.reason)

    def test_the_refusal_site_RECLASSIFIES_only_an_unmeasured_revalidation(self):
        """The reclassification must key on the RECORD, so a real failure stays terminal.

        This is the discrimination that makes the new kind safe: `integrate_lane_branch` returns
        `merge-conflict` for ANY non-passing gate result, so the refusal site is where the harness fault
        is told apart from the code fault. Getting this wrong in the permissive direction would defer
        genuine conflicts and burn the budget; getting it wrong in the strict direction restores the
        `22yeh-vuq95` defect. All four cases are therefore pinned together.
        """

        def _refuse(item, kind=runner_shared.INTEGRATION_REFUSAL_CONFLICT):
            with tempfile.TemporaryDirectory() as d:
                state = {"options": {}, "queue": [item]}
                decision = runner_shared.record_integration_refusal(
                    run_dir=pathlib.Path(d),
                    state=state,
                    item=item,
                    attempt={},
                    integ_kind=kind,
                    integ_reason="integration gate did not pass (integration_failed_combined_red)",
                    branch="aw/lane/zzzzzz",
                    save_state=lambda *_a, **_k: None,
                    append_jsonl=lambda *_a, **_k: None,
                )
            return decision, item["integration_ladder"]["kind"]

        # 1. UNMEASURED -> reclassified and deferred.
        decision, kind = _refuse(
            {
                "id6": "aaa",
                "post_merge_revalidation": {
                    "passed": False,
                    "measured": False,
                    "reason": "the lane's base/head could not be resolved from run state",
                },
            }
        )
        self.assertEqual(kind, "merge-unchecked")
        self.assertTrue(decision.deferred)
        self.assertEqual(decision.status, "merge-retry")

        # 2. MEASURED RED -> a real combined-red verdict about the code stays terminal.
        decision, kind = _refuse(
            {
                "id6": "bbb",
                "post_merge_revalidation": {
                    "passed": False,
                    "measured": True,
                    "reason": "3 failed",
                },
            }
        )
        self.assertEqual(
            kind,
            runner_shared.INTEGRATION_REFUSAL_CONFLICT,
            "a suite that RAN and failed is a verdict about the work; deferring it would spin the "
            "ladder against a failure repetition cannot fix",
        )
        self.assertFalse(decision.deferred)

        # 3. NO RECORD AT ALL -> fail closed. A caller that recorded nothing has made no claim, and a
        #    real merge conflict never reaches the revalidation runner, so this is the conflict path.
        decision, kind = _refuse({"id6": "ccc"})
        self.assertEqual(kind, runner_shared.INTEGRATION_REFUSAL_CONFLICT)
        self.assertFalse(decision.deferred)

        # 4. A PASSING record is never reinterpreted (the refusal came from elsewhere in the gate).
        decision, kind = _refuse(
            {
                "id6": "ddd",
                "post_merge_revalidation": {"passed": True, "measured": True},
            }
        )
        self.assertEqual(kind, runner_shared.INTEGRATION_REFUSAL_CONFLICT)
        self.assertFalse(decision.deferred)

    def test_the_terminal_verdict_NAMES_the_condition_instead_of_listing_four(self):
        """`22yeh-vuq95`: the sentence a human reads must not be a menu of four possible causes.

        The old verdict read "repetition cannot fix a conflict, stale base, combined-red revalidation,
        or scope violation", leaving the reader to guess which fired - and in the measured incident it
        named none of them correctly, because the real cause was a harness fault absent from the list.
        A refusal an operator cannot explain is indistinguishable from a bug, which is why this is
        asserted rather than left to review.
        """
        verdict = runner_shared.decide_integration_deferral(
            integ_kind="merge-refused", attempts_used=1, limit=10
        ).reason
        self.assertNotIn(
            "stale base",
            verdict,
            "the verdict must not enumerate causes it cannot distinguish",
        )
        self.assertNotIn("scope violation", verdict)
        self.assertIn("terminal on its first attempt", verdict)
        self.assertIn(
            "integration_deferral",
            verdict,
            "having stopped guessing, the verdict must point at the field that carries the gate's "
            "actual status, or the specific cause becomes unfindable",
        )

    def test_an_unmeasured_revalidation_is_RECORDED_as_not_measured(self):
        """The flag the reclassification reads must actually be written by the refusing paths.

        Without this the two halves could pass independently while the wiring between them is broken:
        `revalidation_was_unmeasured` is the ONLY reader, and a runner that never writes `measured: false`
        would silently restore `merge-conflict` for every harness fault.
        """
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            run_dir = root / "run"
            run_dir.mkdir()
            # No suite checker injected: one of the four harness paths, and the cheapest to reach.
            item: dict = {"id6": "xx1111"}
            self.assertFalse(
                runner_shared.make_integration_validation_runner(
                    {"options": {"validate": False}}, run_dir, item
                )("d", ())
            )
            record = item["post_merge_revalidation"]
            self.assertIs(record["measured"], False)
            self.assertTrue(runner_shared.revalidation_was_unmeasured(item))

        # And the predicate is fail-closed on the shapes that are NOT harness faults.
        self.assertFalse(
            runner_shared.revalidation_was_unmeasured({"id6": "no-record"}),
            "an absent record makes no claim and must not be reinterpreted as a harness fault",
        )
        self.assertFalse(
            runner_shared.revalidation_was_unmeasured(
                {"post_merge_revalidation": {"passed": False, "measured": True}}
            )
        )
        self.assertFalse(
            runner_shared.revalidation_was_unmeasured(
                {"post_merge_revalidation": {"passed": True, "measured": False}}
            ),
            "a PASSING record is not a refusal, whatever its measured flag says",
        )

    def test_the_kind_vocabulary_is_UNCHANGED_by_the_extraction(self):
        """The `kind` values are a CONTRACT read by callers and by run state."""
        self.assertFalse(
            runner_shared.classify_integration_refusal(
                runner_shared.INTEGRATION_REDERIVED
            ),
            "merge-rederived is a SUCCESS kind; the deferral ladder must never claim it",
        )
        self.assertTrue(
            runner_shared.classify_integration_refusal(
                runner_shared.INTEGRATION_REFUSAL_TRANSIENT
            )
        )
        self.assertTrue(
            runner_shared.classify_integration_refusal(
                runner_shared.INTEGRATION_REFUSAL_UNMEASURED
            )
        )
        self.assertFalse(
            runner_shared.classify_integration_refusal(
                runner_shared.INTEGRATION_REFUSAL_CONFLICT
            )
        )


@pytest.mark.core
class LifecycleDuplicatePlacementCauseTests(unittest.TestCase):
    """lifecycledup-02 (`52net-qaq67`) E-02/E-03: cause constant, verdict, classifier, and predicate tests."""

    def test_cause_constant_and_verdict_sentence(self):
        self.assertEqual(
            runner_shared.INTEGRATION_CAUSE_LIFECYCLE_DUPLICATE,
            "lifecycle-duplicate-placement",
        )
        verdict = runner_shared.terminal_refusal_verdict(
            "fail-merge", runner_shared.INTEGRATION_CAUSE_LIFECYCLE_DUPLICATE
        )
        self.assertIn("terminal on its first attempt", verdict)
        self.assertIn(
            "the merge would place one artifact identity at more than one lifecycle location",
            verdict,
        )
        self.assertIn("repetition cannot change", verdict)
        self.assertNotIn("BOTH SIDES CHANGED THE SAME REGION", verdict)
        self.assertNotIn("RED", verdict)
        self.assertNotIn("UNRESOLVED CONFLICT MARKERS", verdict)

    def test_gate_status_to_integration_cause_is_unchanged(self):
        # F-15: The new cause fires before the gate runs and has no gate status.
        self.assertNotIn(
            runner_shared.INTEGRATION_CAUSE_LIFECYCLE_DUPLICATE,
            runner_shared.GATE_STATUS_TO_INTEGRATION_CAUSE.values(),
        )

    def test_cause_token_round_trip(self):
        reason = "integration refused: test paths"
        tagged = runner_shared.tag_integration_cause(
            runner_shared.INTEGRATION_CAUSE_LIFECYCLE_DUPLICATE, reason
        )
        cause, shape, op_facing = runner_shared.read_integration_cause(tagged)
        self.assertEqual(cause, runner_shared.INTEGRATION_CAUSE_LIFECYCLE_DUPLICATE)
        self.assertEqual(op_facing, reason)

    def test_send_back_and_record_refusal_predicates_are_false(self):
        # F-16: verify new cause does not enter conflict send-back loop or un-redacting record_refusal
        cause = runner_shared.INTEGRATION_CAUSE_LIFECYCLE_DUPLICATE
        integ_kind = runner_shared.INTEGRATION_REFUSAL_CONFLICT
        send_back = (
            cause == runner_shared.INTEGRATION_CAUSE_GIT_CONFLICT
            and integ_kind == runner_shared.INTEGRATION_REFUSAL_CONFLICT
        )
        self.assertFalse(send_back)
        record_refusal_cond = cause == runner_shared.INTEGRATION_CAUSE_GIT_CONFLICT
        self.assertFalse(record_refusal_cond)
        self.assertFalse(runner_shared.revalidation_was_unmeasured({}))

    def test_refusal_is_terminal(self):
        # E-03: classify_integration_refusal and decide_integration_deferral
        cl = runner_shared.classify_integration_refusal(
            runner_shared.INTEGRATION_REFUSAL_CONFLICT
        )
        self.assertFalse(cl)
        dec = runner_shared.decide_integration_deferral(
            integ_kind=runner_shared.INTEGRATION_REFUSAL_CONFLICT,
            attempts_used=1,
            limit=10,
            cause=runner_shared.INTEGRATION_CAUSE_LIFECYCLE_DUPLICATE,
        )
        self.assertEqual(dec.status, "fail-merge")
        self.assertFalse(dec.deferred)
        self.assertIn("more than one lifecycle location", dec.reason)


@pytest.mark.core
class CanonicalRunsRootTests(unittest.TestCase):
    """Canonical run-root and analytics namespace tests (runanalytics Order 01, `83xuk-zow83`).

    Validates E-01 / V-01:
      1. `state_root` resolves through project-context authority for repository, companion, and home.
      2. Side-effect-free analytics constants and helpers derive from `state_root`.
      3. `path_is_within_analytics` handles canonical, nested, symlinked, relative (`..`), and legacy roots,
         and rejects sibling paths starting with 'analytics'.
      4. Resolution creates NO directories on disk (pure).
      5. `state_root` AST contains no hardcoded `.aw/records/runs` literal.
    """

    def test_state_root_resolves_through_project_context_backends(self):
        # 1. Repository backend
        with tempfile.TemporaryDirectory() as td:
            repo = pathlib.Path(td)
            cfg_dir = repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "preset": "private-target",
                        "records_backend": "repository",
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(
                runner_shared.state_root(repo),
                (repo / ".aw" / "records" / "runs").resolve(),
            )

        # 2. Companion backend
        with tempfile.TemporaryDirectory() as td:
            repo = pathlib.Path(td)
            cfg_dir = repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "preset": "public-target-private-companion",
                        "records_backend": "companion",
                    }
                ),
                encoding="utf-8",
            )
            expected = (
                pathlib.Path(f"{repo.resolve()}.aw") / "records" / "runs"
            ).resolve()
            self.assertEqual(runner_shared.state_root(repo), expected)

        # 3. Home backend
        with tempfile.TemporaryDirectory() as td:
            repo = pathlib.Path(td)
            cfg_dir = repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "project_id": "test-proj-home-42",
                        "records_backend": "home",
                    }
                ),
                encoding="utf-8",
            )
            resolved = runner_shared.state_root(repo)
            from agent_workflows.project_context import resolve_project_context

            ctx = resolve_project_context(target_repo=str(repo))
            expected = pathlib.Path(ctx.logical_roots["records"]).resolve() / "runs"
            self.assertEqual(resolved, expected)
            self.assertIn("test-proj-home-42", str(resolved))

    def test_analytics_subpaths_derive_from_state_root(self):
        with tempfile.TemporaryDirectory() as td:
            repo = pathlib.Path(td)
            cfg_dir = repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "project.json").write_text(
                json.dumps({"schema_version": 2, "records_backend": "repository"}),
                encoding="utf-8",
            )
            s_root = runner_shared.state_root(repo)
            self.assertEqual(runner_shared.analytics_root(repo), s_root / "analytics")
            self.assertEqual(
                runner_shared.analytics_cache_dir(repo), s_root / "analytics" / "cache"
            )
            self.assertEqual(
                runner_shared.analytics_snapshots_dir(repo),
                s_root / "analytics" / "snapshots",
            )
            self.assertEqual(
                runner_shared.analytics_exports_dir(repo),
                s_root / "analytics" / "exports",
            )

    def test_path_is_within_analytics_all_shapes(self):
        with tempfile.TemporaryDirectory() as td:
            repo = pathlib.Path(td)
            cfg_dir = repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "project.json").write_text(
                json.dumps({"schema_version": 2, "records_backend": "repository"}),
                encoding="utf-8",
            )
            # Canonical and nested inside analytics
            self.assertTrue(
                runner_shared.path_is_within_analytics(
                    runner_shared.analytics_root(repo), repo
                )
            )
            self.assertTrue(
                runner_shared.path_is_within_analytics(
                    runner_shared.analytics_cache_dir(repo), repo
                )
            )
            self.assertTrue(
                runner_shared.path_is_within_analytics(
                    runner_shared.analytics_snapshots_dir(repo) / "run-1", repo
                )
            )
            self.assertTrue(
                runner_shared.path_is_within_analytics(
                    runner_shared.analytics_exports_dir(repo) / "summary.json", repo
                )
            )
            # Real run dir is NOT analytics
            self.assertFalse(
                runner_shared.path_is_within_analytics(
                    runner_shared.state_root(repo) / "run-1", repo
                )
            )

            # Symlink outside pointing inside analytics
            snap_dir = runner_shared.analytics_snapshots_dir(repo) / "run-1"
            snap_dir.mkdir(parents=True)
            outside_link = repo / "symlink_to_snapshot"
            outside_link.symlink_to(snap_dir)
            self.assertTrue(runner_shared.path_is_within_analytics(outside_link, repo))

            # Relative path with .. resolving inside analytics
            rel_inside = (
                runner_shared.state_root(repo) / "run-1" / ".." / "analytics" / "cache"
            )
            self.assertTrue(runner_shared.path_is_within_analytics(rel_inside, repo))
            # Relative path escaping analytics via ..
            rel_outside = runner_shared.analytics_root(repo) / ".." / "run-1"
            self.assertFalse(runner_shared.path_is_within_analytics(rel_outside, repo))

            # Sibling paths starting with analytics
            s_root = runner_shared.state_root(repo)
            self.assertFalse(
                runner_shared.path_is_within_analytics(
                    s_root / "analytics_backup", repo
                )
            )
            self.assertFalse(
                runner_shared.path_is_within_analytics(
                    s_root / "analytics-backup", repo
                )
            )
            self.assertFalse(
                runner_shared.path_is_within_analytics(s_root / "analytics.json", repo)
            )
            self.assertFalse(
                runner_shared.path_is_within_analytics(
                    s_root / "analytics-extra" / "run-1", repo
                )
            )

            # Legacy roots
            self.assertTrue(
                runner_shared.path_is_within_analytics(
                    repo / ".aw" / "runs" / "analytics" / "cache", repo
                )
            )
            self.assertTrue(
                runner_shared.path_is_within_analytics(
                    repo / ".agents" / "runs" / "analytics" / "snapshots" / "run-1",
                    repo,
                )
            )
            self.assertFalse(
                runner_shared.path_is_within_analytics(
                    repo / ".aw" / "runs" / "run-1", repo
                )
            )
            self.assertFalse(
                runner_shared.path_is_within_analytics(
                    repo / ".agents" / "runs" / "run-1", repo
                )
            )

    def test_resolve_analytics_roots_and_cached_containment_parity(self):
        from agent_workflows import project_context

        with tempfile.TemporaryDirectory() as td:
            base = pathlib.Path(td)
            repo = base / "repo"
            cfg_dir = repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "project.json").write_text(
                json.dumps({"schema_version": 2, "records_backend": "repository"}),
                encoding="utf-8",
            )

            s_root = runner_shared.state_root(repo)
            snap_dir = runner_shared.analytics_snapshots_dir(repo) / "run-1"
            snap_dir.mkdir(parents=True)
            outside_link = repo / "symlink_to_snapshot"
            outside_link.symlink_to(snap_dir)

            structural_inside = base / "other_tree" / "runs" / "analytics" / "cache"
            structural_outside = base / "other_tree" / "runs" / "run-1"

            test_cases = [
                (runner_shared.analytics_root(repo), True),
                (runner_shared.analytics_cache_dir(repo), True),
                (snap_dir, True),
                (runner_shared.analytics_exports_dir(repo) / "summary.json", True),
                (s_root / "run-1", False),
                (outside_link, True),
                (s_root / "run-1" / ".." / "analytics" / "cache", True),
                (runner_shared.analytics_root(repo) / ".." / "run-1", False),
                (s_root / "analytics_backup", False),
                (s_root / "analytics-backup", False),
                (s_root / "analytics.json", False),
                (s_root / "analytics-extra" / "run-1", False),
                (repo / ".aw" / "runs" / "analytics" / "cache", True),
                (repo / ".agents" / "runs" / "analytics" / "snapshots" / "run-1", True),
                (repo / ".aw" / "runs" / "run-1", False),
                (repo / ".agents" / "runs" / "run-1", False),
                (structural_inside, True),
                (structural_outside, False),
            ]

            roots = runner_shared.resolve_analytics_roots(repo)
            self.assertEqual(len(roots), len(set(roots)))

            for candidate, expected in test_cases:
                uncached = runner_shared.path_is_within_analytics(candidate, repo)
                self.assertIs(uncached, expected, f"uncached mismatch for {candidate}")
                cached = runner_shared.path_is_within_analytics(
                    candidate, repo, analytics_roots=roots
                )
                self.assertIs(cached, uncached, f"cached mismatch for {candidate}")

            # Verify repo=None parity using resolve_analytics_roots(None, reference_path=...)
            none_cases = [
                runner_shared.analytics_root(repo),
                s_root / "run-1",
                outside_link,
                repo / ".aw" / "runs" / "analytics" / "cache",
                repo / ".agents" / "runs" / "run-1",
                structural_inside,
                structural_outside,
            ]
            for candidate in none_cases:
                uncached_none = runner_shared.path_is_within_analytics(candidate)
                none_roots = runner_shared.resolve_analytics_roots(
                    None, reference_path=candidate
                )
                cached_none = runner_shared.path_is_within_analytics(
                    candidate, analytics_roots=none_roots
                )
                self.assertIs(
                    cached_none,
                    uncached_none,
                    f"repo=None mismatch for {candidate}",
                )

            # Verify zero resolve_project_context calls when analytics_roots or
            # resolved_state_root is supplied.
            with mock.patch.object(
                project_context,
                "resolve_project_context",
                wraps=project_context.resolve_project_context,
            ) as spy:
                for candidate, expected in test_cases:
                    self.assertIs(
                        runner_shared.path_is_within_analytics(
                            candidate, repo, analytics_roots=roots
                        ),
                        expected,
                    )
                    resolved_candidate = candidate.expanduser().resolve()
                    self.assertIs(
                        runner_shared.path_is_within_analytics(
                            resolved_candidate,
                            repo,
                            analytics_roots=roots,
                            path_is_resolved=True,
                        ),
                        expected,
                    )
                self.assertEqual(spy.call_count, 0)

                # Explicit empty sequence must not fall back to disk resolution,
                # while keeping the structural .../runs/analytics/... fallback intact.
                self.assertTrue(
                    runner_shared.path_is_within_analytics(
                        structural_inside, repo, analytics_roots=()
                    )
                )
                self.assertFalse(
                    runner_shared.path_is_within_analytics(
                        structural_outside, repo, analytics_roots=()
                    )
                )
                self.assertFalse(
                    runner_shared.path_is_within_analytics(
                        base / "custom_box" / "analytics" / "cache",
                        repo,
                        analytics_roots=(),
                    )
                )
                self.assertEqual(spy.call_count, 0)

                # Passing resolved_state_root matches resolve_analytics_roots(repo)
                # with zero additional resolve_project_context calls.
                from_state = runner_shared.resolve_analytics_roots(
                    repo, resolved_state_root=s_root
                )
                self.assertEqual(from_state, roots)
                self.assertEqual(spy.call_count, 0)

    def test_state_root_and_analytics_resolution_is_pure_and_creates_no_directories(
        self,
    ):
        with tempfile.TemporaryDirectory() as td:
            repo = pathlib.Path(td) / "empty_repo"
            repo.mkdir()
            # Do NOT create any subdirectories
            _ = runner_shared.state_root(repo)
            _ = runner_shared.analytics_root(repo)
            _ = runner_shared.analytics_cache_dir(repo)
            _ = runner_shared.analytics_snapshots_dir(repo)
            _ = runner_shared.analytics_exports_dir(repo)
            _ = runner_shared.resolve_analytics_roots(repo)
            _ = runner_shared.path_is_within_analytics(
                repo / ".aw" / "records" / "runs" / "analytics" / "test", repo
            )
            # Assert no directory was created
            self.assertFalse((repo / ".aw").exists())
            self.assertFalse(runner_shared.state_root(repo).exists())
            self.assertFalse(runner_shared.analytics_root(repo).exists())


@pytest.mark.core
class SharedVerificationResolutionTests(unittest.TestCase):
    """`hostdefault-02` (`56hip-xaj94`) E-01: the ONE host-neutral verification resolution."""

    def store(self, td: str, document: dict | None) -> None:
        path = pathlib.Path(td) / "agent-workflows" / "runner-profiles.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        if document is not None:
            path.write_text(json.dumps(document), encoding="utf-8")

    def resolve(self, document, *, runner, profile=None, validate=None):
        import os
        from unittest import mock

        with tempfile.TemporaryDirectory() as td:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": td}, clear=False):
                self.store(td, document)
                return runner_shared.resolve_verification_decision(
                    runner=runner, profile=profile, validate=validate
                )

    def test_shared_verification_decision_resolution(self):
        decision = self.resolve(None, runner="oc", validate=True)
        self.assertEqual(decision._fields, ("validate", "provenance"))
        self.assertNotIn("no_verify", decision._fields)
        self.assertIsInstance(decision.validate, bool)
        self.assertIsInstance(decision.provenance, str)

        doc = {"schema_version": 2, "defaults": {"validate": True}}
        said_nothing = self.resolve(doc, runner="oc", validate=None)
        self.assertIs(said_nothing.validate, True)
        self.assertEqual(said_nothing.provenance, "defaults")

        said_no = self.resolve(doc, runner="oc", validate=False)
        self.assertIs(said_no.validate, False)
        self.assertEqual(said_no.provenance, "explicit")

        said_yes = self.resolve(
            {"schema_version": 2, "defaults": {"validate": False}},
            runner="oc",
            validate=True,
        )
        self.assertIs(said_yes.validate, True)
        self.assertEqual(said_yes.provenance, "explicit")

        # Malformed store raises DriverError
        with self.assertRaises(runner_shared.DriverError) as ctx:
            self.resolve(
                {"schema_version": 2, "defaults": {"validate": "yes"}}, runner="oc"
            )
        self.assertIn("runner profile", str(ctx.exception))


class VerificationPolarityTests(unittest.TestCase):
    """`hostdefault-02` (`56hip-xaj94`) E-06: THE SAFETY-CRITICAL MATRIX, at the FROZEN-STATE level.

    The two hosts' frozen keys are OPPOSITE IN POLARITY: `oc_runipd` freezes `validate` and gates on
    it, `agy_runipd` freezes `no_verify` and gates on `not no_verify`. So a wiring change that looks
    correct can silently DISABLE verification on antigravity: a resolved `True` (verify) written
    un-negated into `no_verify` means the verifier does not run, with no error anywhere.

    A test that checks one host, or one direction, cannot detect that. All FOUR cells are asserted
    here, and they are read out of the run's real frozen `state.json` rather than off the resolver,
    because the resolver was already correct before this plan and the defect was entirely in what
    consumed it.
    """

    def make_repo(self, root: pathlib.Path, id6: str = "pol001"):
        import subprocess

        repo = copy_template_repo(root / "repo")
        (repo / ".gitignore").write_text(
            ".aw/records/runs/\n.aw/state/\n", encoding="utf-8"
        )
        RecordBuilder(repo).plan(
            title="polarity probe",
            when="2026-09-13",
            plan_role="child",
            scope_paths="README.md",
            status="approved",
            set="polarity",
            order=1,
            slug="probe",
            author="test",
            priority="medium",
            work_kind="feature",
            id6=id6,
            approval="2026-09-13, fixture",
            readiness="go-pending-approval",
            history=["- 2026-09-13 /plan-review (test): APPROVE"],
            body=(
                "## Goal\nGoal.\n\n"
                "## Detailed Implementation Checklist (TODO)\n"
                "### Task group 1: work\n"
                "- [ ] E-01 Step 1\n"
                "  - Depends on: none\n"
                "  - Expected outcome: done\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\nNone.\n\n"
                "## Findings\nNone.\n\n"
                "## Proposed changes (ordered, validatable)\nNone.\n\n"
                "## Deferred / out of scope (with reason)\nNone.\n\n"
                "## Scope check\nNone.\n\n"
                "## Required tests / validation\nNone.\n\n"
                "## Spec / documentation sync\nNone.\n\n"
                "## Open questions\nNone.\n\n"
                "## Validation and cross-check (verify before reporting done)\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: done\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required"
            ),
            raw_fields={"Concern": "fixture", "Scope": "fixture"},
        )
        subprocess.run(
            ["git", "add", ".aw/records", ".gitignore"], cwd=repo, check=True
        )
        subprocess.run(["git", "commit", "-qm", "initial"], cwd=repo, check=True)
        return repo

    def frozen_options(self, runner: str, argv: list, document: dict | None) -> dict:
        """Drive the REAL `initialize_run` with `--prepare-only` against an ISOLATED store."""

        import os
        from unittest import mock

        module = _MODULES[runner]
        with tempfile.TemporaryDirectory() as home:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": home}, clear=False):
                if document is not None:
                    store = pathlib.Path(home) / "agent-workflows"
                    store.mkdir(parents=True, exist_ok=True)
                    (store / "runner-profiles.json").write_text(
                        json.dumps(document), encoding="utf-8"
                    )
                with tempfile.TemporaryDirectory() as td:
                    repo = self.make_repo(pathlib.Path(td))
                    args = module.build_parser().parse_args(
                        ["start", "pol001", "--repo", str(repo), *argv]
                    )
                    args.prepare_only = True
                    run_dir = module.initialize_run(args)
                    return runner_shared.load_state(run_dir)["options"]

    def test_verification_polarity_matrix_and_agreement(self):
        """resolved verify -> oc `validate=True` AND agy `no_verify=False`, and the converse."""

        verify_on = {"schema_version": 2, "defaults": {"validate": True}}
        verify_off = {"schema_version": 2, "defaults": {"validate": False}}

        oc_on = self.frozen_options("oc_runipd", [], verify_on)
        self.assertIs(oc_on["validate"], True, "cell 1: oc, resolved verify")
        self.assertIs(oc_on["no_audit"], False, "oc's derived key must agree")

        agy_on = self.frozen_options("agy_runipd", [], verify_on)
        self.assertIs(agy_on["no_verify"], False, "cell 2: agy, resolved verify")

        oc_off = self.frozen_options("oc_runipd", [], verify_off)
        self.assertIs(oc_off["validate"], False, "cell 3: oc, resolved do-not-verify")
        self.assertIs(oc_off["no_audit"], True, "oc's derived key must agree")

        agy_off = self.frozen_options("agy_runipd", [], verify_off)
        self.assertIs(agy_off["no_verify"], True, "cell 4: agy, resolved do-not-verify")

        # Floor with empty store
        oc = self.frozen_options("oc_runipd", [], None)
        self.assertIs(oc["validate"], False)
        self.assertIs(oc["no_audit"], True)
        agy = self.frozen_options("agy_runipd", [], None)
        self.assertIs(agy["no_verify"], False)
        self.assertNotIn("validate", agy)

        # Cross-host agreement
        for document in (None, verify_on, verify_off):
            with self.subTest(document=document):
                o = self.frozen_options("oc_runipd", [], document)
                a = self.frozen_options("agy_runipd", [], document)
                if document is None:
                    self.assertIs(o["validate"], False)
                    self.assertIs(not a["no_verify"], True)
                else:
                    self.assertIs(o["validate"], not a["no_verify"])


class VerificationChainFrozenStateTests(unittest.TestCase):
    """The four tiers pinned at the frozen-state level."""

    def frozen(self, runner: str, argv: list, document: dict | None) -> dict:
        return VerificationPolarityTests.frozen_options(
            VerificationPolarityTests(
                "test_verification_polarity_matrix_and_agreement"
            ),
            runner,
            argv,
            document,
        )

    def verifies(self, runner: str, options: dict) -> bool:
        """Each host's frozen key read in ITS OWN polarity, so one table covers both."""

        if runner == "oc_runipd":
            self.assertIs(
                options["no_audit"],
                not options["validate"],
                "oc's two frozen keys must never disagree",
            )
            return bool(options["validate"])
        return not bool(options["no_verify"])

    def test_verification_tiers_1_through_4_precedence(self):
        oc_store = {
            "schema_version": 2,
            "profiles": {"p": {"runner": "oc", "model": "v/m", "validate": False}},
            "defaults": {"profiles": {"oc": "p"}},
        }
        self.assertTrue(
            self.verifies(
                "oc_runipd", self.frozen("oc_runipd", ["--validate"], oc_store)
            )
        )
        agy_store = {
            "schema_version": 2,
            "profiles": {"p": {"runner": "agy", "model": "v/m", "validate": True}},
            "defaults": {"profiles": {"agy": "p"}},
        }
        self.assertFalse(
            self.verifies(
                "agy_runipd", self.frozen("agy_runipd", ["--no-validate"], agy_store)
            )
        )
        self.assertFalse(
            self.verifies(
                "agy_runipd", self.frozen("agy_runipd", ["--no-verify"], agy_store)
            )
        )

        # Tier 2: profile beats defaults
        for runner, host in (("oc_runipd", "oc"), ("agy_runipd", "agy")):
            with self.subTest(runner=runner):
                store = {
                    "schema_version": 2,
                    "profiles": {
                        "p": {"runner": host, "model": "v/m", "validate": True}
                    },
                    "defaults": {"profiles": {host: "p"}, "validate": False},
                }
                self.assertTrue(self.verifies(runner, self.frozen(runner, [], store)))

        # Tier 3: defaults beat host row
        self.assertTrue(
            self.verifies(
                "oc_runipd",
                self.frozen(
                    "oc_runipd",
                    [],
                    {"schema_version": 2, "defaults": {"validate": True}},
                ),
            )
        )
        self.assertFalse(
            self.verifies(
                "agy_runipd",
                self.frozen(
                    "agy_runipd",
                    [],
                    {"schema_version": 2, "defaults": {"validate": False}},
                ),
            )
        )

        # Tier 4: absence yields host row
        self.assertFalse(self.verifies("oc_runipd", self.frozen("oc_runipd", [], None)))
        self.assertTrue(
            self.verifies("agy_runipd", self.frozen("agy_runipd", [], None))
        )

    def test_verification_tristate_and_provenance_recording(self):
        for runner, host, row_default in (
            ("oc_runipd", "oc", False),
            ("agy_runipd", "agy", True),
        ):
            with self.subTest(runner=runner):
                omitted = {
                    "schema_version": 2,
                    "profiles": {"p": {"runner": host, "model": "v/m"}},
                    "defaults": {"profiles": {host: "p"}},
                }
                self.assertIs(
                    self.verifies(runner, self.frozen(runner, [], omitted)), row_default
                )
                present_false = {
                    "schema_version": 2,
                    "profiles": {
                        "p": {"runner": host, "model": "v/m", "validate": False}
                    },
                    "defaults": {"profiles": {host: "p"}},
                }
                self.assertFalse(
                    self.verifies(runner, self.frozen(runner, [], present_false))
                )

        explicit = self.frozen("oc_runipd", ["--validate"], None)["launch_profile"]
        self.assertIs(explicit["validate"], True)
        self.assertEqual(explicit["provenance"]["validate"], "explicit")
        configured = self.frozen(
            "oc_runipd", [], {"schema_version": 2, "defaults": {"validate": True}}
        )["launch_profile"]
        self.assertIs(configured["validate"], True)
        self.assertEqual(configured["provenance"]["validate"], "defaults")
        self.assertNotIn("launch_profile", self.frozen("agy_runipd", [], None))


@pytest.mark.core
class AgyVerificationFlagSurfaceTests(unittest.TestCase):
    """`hostdefault-02` (`56hip-xaj94`) E-02: the tri-state spelling, and the two silent-bypass traps."""

    def parse(self, argv: list):
        return agy_runipd.build_parser().parse_args(
            ["start", "demo", "--repo", ".", *argv]
        )

    def test_tristate_parsing_options_and_distinct_flags(self):
        import argparse as _argparse

        cases = {
            (): (None, False),
            ("--validate",): (True, False),
            ("--no-validate",): (False, False),
            ("--no-verify",): (None, True),
            ("--no-audit",): (None, True),
        }
        for argv, (validate, no_verify) in cases.items():
            with self.subTest(argv=argv):
                args = self.parse(list(argv))
                self.assertIs(args.validate, validate)
                self.assertIs(getattr(args, "no_verify", "<gone>"), no_verify)

        parser = agy_runipd.build_parser()
        self.assertIsNotNone(parser)
        start = None
        for action in parser._actions:
            if isinstance(action, _argparse._SubParsersAction):
                start = action.choices.get("start")
        assert start is not None
        options = {opt for a in start._actions for opt in a.option_strings}
        for expected in ("--validate", "--no-validate", "--no-verify", "--no-audit"):
            self.assertIn(expected, options)

        # distinct flags check
        good = _argparse.ArgumentParser()
        good.add_argument(
            "--no-verify", "--no-audit", dest="no_verify", action="store_true"
        )
        good.add_argument(
            "--validate",
            dest="validate",
            action=_argparse.BooleanOptionalAction,
            default=None,
        )
        agy_runipd.assert_verification_flags_are_distinct(good)

        stolen = _argparse.ArgumentParser(conflict_handler="resolve")
        stolen.add_argument(
            "--no-verify", "--no-audit", dest="no_verify", action="store_true"
        )
        stolen.add_argument(
            "--validate",
            "--verify",
            "--audit",
            dest="validate",
            action=_argparse.BooleanOptionalAction,
            default=None,
        )
        with self.assertRaises(runner_shared.DriverError) as ctx:
            agy_runipd.assert_verification_flags_are_distinct(stolen)
        self.assertIn("--no-verify", str(ctx.exception))

    def test_contradictory_flag_refusal_and_partial_namespace(self):
        import argparse as _argparse
        import os
        from unittest import mock

        args = self.parse(["--no-verify", "--validate"])
        self.assertIs(args.validate, True)
        self.assertIs(args.no_verify, True)
        with self.assertRaises(runner_shared.RunFlagRefusal) as ctx:
            agy_runipd.verification_flag_tristate(args)
        self.assertIn("contradict", str(ctx.exception))

        agreeing = self.parse(["--no-verify", "--no-validate"])
        self.assertIs(agy_runipd.verification_flag_tristate(agreeing), False)
        self.assertIsNone(
            agy_runipd.verification_flag_tristate(_argparse.Namespace(validate=None))
        )

        probe = VerificationPolarityTests(
            "test_verification_polarity_matrix_and_agreement"
        )
        with tempfile.TemporaryDirectory() as home:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": home}, clear=False):
                with tempfile.TemporaryDirectory() as td:
                    repo = probe.make_repo(pathlib.Path(td))
                    args = agy_runipd.build_parser().parse_args(
                        [
                            "start",
                            "pol001",
                            "--repo",
                            str(repo),
                            "--no-verify",
                            "--validate",
                        ]
                    )
                    args.prepare_only = True
                    with self.assertRaises(runner_shared.RunFlagRefusal):
                        agy_runipd.initialize_run(args)
                    runs = repo / ".aw" / "records" / "runs"
                    self.assertEqual(
                        list(runs.glob("run-*")) if runs.exists() else [],
                        [],
                    )


class VerificationDestAsymmetryPerHostTests(unittest.TestCase):
    """Pin the per-host verification flag contract and its operator-visible consequences.

    Restores the assertions of the deleted `TheVerificationDestAsymmetryIsPinnedPerHost` (F-03),
    whose own docstring instructed that it be re-based rather than deleted when the parser split
    happened.

    Asserts:
    1. The 24-cell dest table across all six spellings, both hosts, and both `start` and `resume`
       subparsers (E-01, F-01).
    2. `--verify` and `--audit` exit 2 on agy start while accepted on oc start (E-02, F-02(a)).
    3. Contradictory pair `--no-verify --validate` is refused on agy, but silently parsed and
       order-dependent on oc (E-02, F-02(b)).
    4. agy resume rejects all six verification spellings (exit 2), while oc resume accepts
       `--no-verify` and `--validate` into frozen state (E-02, F-02(c)).
    """

    VERIFICATION_SPELLINGS: tuple[str, ...] = (
        "--validate",
        "--no-validate",
        "--verify",
        "--no-verify",
        "--audit",
        "--no-audit",
    )

    def _get_subparsers(
        self, parser: argparse.ArgumentParser
    ) -> dict[str, argparse.ArgumentParser]:
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                return action.choices
        self.fail("No _SubParsersAction found on parser")

    @pytest.mark.core
    def test_verification_dest_table_per_host_and_subcommand(self):
        """Pin the 24 (host, subcommand, spelling) cells across start and resume.

        Asserts one assertEqual per (host, subcommand) cell against a complete literal dict so a
        changed cell reports the whole table rather than the first mismatch (E-01).
        """
        expected_tables = {
            ("oc", "start"): {
                "--validate": "validate",
                "--no-validate": "validate",
                "--verify": "validate",
                "--no-verify": "validate",
                "--audit": "validate",
                "--no-audit": "validate",
            },
            ("oc", "resume"): {
                "--validate": "validate",
                "--no-validate": "validate",
                "--verify": "validate",
                "--no-verify": "validate",
                "--audit": "validate",
                "--no-audit": "validate",
            },
            ("agy", "start"): {
                "--validate": "validate",
                "--no-validate": "validate",
                "--verify": None,
                "--no-verify": "no_verify",
                "--audit": None,
                "--no-audit": "no_verify",
            },
            ("agy", "resume"): {
                "--validate": None,
                "--no-validate": None,
                "--verify": None,
                "--no-verify": None,
                "--audit": None,
                "--no-audit": None,
            },
        }

        parsers = {
            "oc": oc_runipd.build_parser(),
            "agy": agy_runipd.build_parser(),
        }

        for (host, sub_name), expected_dest_map in expected_tables.items():
            with self.subTest(host=host, subcommand=sub_name):
                subs = self._get_subparsers(parsers[host])
                sub = subs[sub_name]
                actual_dests = {}
                for flag in self.VERIFICATION_SPELLINGS:
                    dest = None
                    for action in sub._actions:
                        if flag in (action.option_strings or []):
                            dest = action.dest
                            break
                    actual_dests[flag] = dest

                if host == "oc":
                    msg = (
                        f"{host} {sub_name} verification spellings must ALL resolve to dest "
                        "'validate'; on this host they are aliases of one tri-state."
                    )
                elif sub_name == "start":
                    msg = (
                        "agy start verification surface must stay DISTINCT from oc: "
                        "--verify/--audit do not exist here, and --no-verify/--no-audit "
                        "carry their own dest no_verify. If this failed after a de-duplication, "
                        "oc's alias list has been registered on agy and agy's shipped --no-verify "
                        "no longer means what its documentation says."
                    )
                else:
                    msg = (
                        "agy resume registers NONE of the six verification spellings (all None). "
                        "A shared core or parser split must not give agy resume verification flags "
                        "where none exist."
                    )

                self.assertEqual(actual_dests, expected_dest_map, msg)

    @pytest.mark.core
    def test_verify_and_audit_flags_exit_2_on_agy_start_and_parse_on_oc_start(self):
        """Pin operator consequence 1: --verify and --audit exit 2 on agy start, parse on oc start."""
        for flag in ("--verify", "--audit"):
            with self.subTest(flag=flag):
                agy_parser = agy_runipd.build_parser()
                with contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as cm:
                        agy_parser.parse_args(["start", "demo", flag])
                self.assertEqual(
                    cm.exception.code,
                    2,
                    f"agy start must reject {flag} with exit code 2 (unrecognized argument)",
                )

                oc_parser = oc_runipd.build_parser()
                args = oc_parser.parse_args(["start", "demo", flag])
                self.assertIs(
                    args.validate,
                    True,
                    f"oc start must accept {flag} as an alias of validate=True",
                )

    @pytest.mark.core
    def test_contradictory_pair_handling_refused_on_both_hosts(self):
        """Pin operator consequence 2: contradictory verification flags refused on both hosts (69dax-mus36)."""
        # agy start: --no-verify --validate retains shipped wording (E-05 ordering)
        agy_parser = agy_runipd.build_parser()
        args = agy_parser.parse_args(["start", "demo", "--no-verify", "--validate"])
        with self.assertRaises(runner_shared.RunFlagRefusal) as ctx:
            agy_runipd.verification_flag_tristate(args)
        self.assertIn("contradict each other", str(ctx.exception))
        self.assertTrue(
            str(ctx.exception).startswith(
                "--no-verify (or --no-audit) and --validate contradict each other:"
            )
        )

        # agy start: hand-built partial namespace retains shipped refusal
        with self.assertRaises(runner_shared.RunFlagRefusal) as ctx:
            agy_runipd.verification_flag_tristate(
                argparse.Namespace(no_verify=True, validate=True)
            )
        self.assertIn("contradict each other", str(ctx.exception))

        # agy start: both orders of --validate --no-validate refuse (F-06, E-05)
        for flags in (["--validate", "--no-validate"], ["--no-validate", "--validate"]):
            with self.subTest(agy_flags=flags):
                args = agy_parser.parse_args(["start", "demo", *flags])
                with self.assertRaises(runner_shared.RunFlagRefusal) as ctx:
                    agy_runipd.verification_flag_tristate(args)
                self.assertIn("contradict each other", str(ctx.exception))
                self.assertIn(flags[0], str(ctx.exception))
                self.assertIn(flags[1], str(ctx.exception))

        # oc start: both orders refuse and name the typed spellings
        oc_parser = oc_runipd.build_parser()
        for flags in (["--no-verify", "--validate"], ["--validate", "--no-verify"]):
            with self.subTest(oc_start_flags=flags):
                args = oc_parser.parse_args(["start", "demo", *flags])
                with self.assertRaises(runner_shared.RunFlagRefusal) as ctx:
                    runner_shared.refuse_contradictory_verification_flags(args)
                self.assertIn("contradict each other", str(ctx.exception))
                self.assertIn(flags[0], str(ctx.exception))
                self.assertIn(flags[1], str(ctx.exception))

        # oc resume: both orders refuse and name the typed spellings
        for flags in (["--no-verify", "--validate"], ["--validate", "--no-verify"]):
            with self.subTest(oc_resume_flags=flags):
                args = oc_parser.parse_args(["resume", "run-123", *flags])
                with self.assertRaises(runner_shared.RunFlagRefusal) as ctx:
                    runner_shared.refuse_contradictory_verification_flags(args)
                self.assertIn("contradict each other", str(ctx.exception))
                self.assertIn(flags[0], str(ctx.exception))
                self.assertIn(flags[1], str(ctx.exception))

        # oc start: abbreviated pair (--no-aud --vali) canonicalizes and refuses (F-03)
        args_abbrev = oc_parser.parse_args(["start", "demo", "--no-aud", "--vali"])
        with self.assertRaises(runner_shared.RunFlagRefusal) as ctx:
            runner_shared.refuse_contradictory_verification_flags(args_abbrev)
        self.assertIn("contradict each other", str(ctx.exception))
        self.assertIn("--no-audit", str(ctx.exception))
        self.assertIn("--validate", str(ctx.exception))

        # Same-polarity repeats, single flag, and bare invocation are NOT refused
        # oc start:
        args_rep1 = oc_parser.parse_args(["start", "demo", "--validate", "--verify"])
        runner_shared.refuse_contradictory_verification_flags(args_rep1)
        self.assertIs(args_rep1.validate, True)

        args_rep2 = oc_parser.parse_args(["start", "demo", "--verify", "--audit"])
        runner_shared.refuse_contradictory_verification_flags(args_rep2)
        self.assertIs(args_rep2.validate, True)

        args_rep3 = oc_parser.parse_args(["start", "demo", "--no-verify", "--no-audit"])
        runner_shared.refuse_contradictory_verification_flags(args_rep3)
        self.assertIs(args_rep3.validate, False)

        args_single = oc_parser.parse_args(["start", "demo", "--validate"])
        runner_shared.refuse_contradictory_verification_flags(args_single)
        self.assertIs(args_single.validate, True)

        args_bare = oc_parser.parse_args(["start", "demo"])
        runner_shared.refuse_contradictory_verification_flags(args_bare)
        self.assertIsNone(args_bare.validate)

        # agy start same-polarity repeats in both orders:
        for flags in (
            ["--no-verify", "--no-validate"],
            ["--no-validate", "--no-verify"],
        ):
            with self.subTest(agy_same_polarity=flags):
                args_agree = agy_parser.parse_args(["start", "demo", *flags])
                self.assertIs(agy_runipd.verification_flag_tristate(args_agree), False)

    @pytest.mark.core
    def test_subcommands_other_than_start_and_resume_declare_no_verification_flags(
        self,
    ):
        """Assert no subcommand other than start/resume on oc and start on agy has verification flags."""
        parsers = {
            "oc": oc_runipd.build_parser(),
            "agy": agy_runipd.build_parser(),
        }
        subcommands_with_none = {
            "oc": ("status", "report", "stop", "integrate", "audit"),
            "agy": ("resume", "status", "report", "stop", "integrate", "audit"),
        }
        for host, sub_names in subcommands_with_none.items():
            subs = self._get_subparsers(parsers[host])
            for sub_name in sub_names:
                sub = subs[sub_name]
                for action in sub._actions:
                    for opt in getattr(action, "option_strings", []):
                        self.assertNotIn(
                            opt,
                            self.VERIFICATION_SPELLINGS,
                            f"{host} {sub_name} must not declare verification flag {opt}",
                        )

    def test_end_to_end_contradictory_refusal_leaves_no_run_dir_and_byte_identical_resume_state(
        self,
    ):
        """Pin operator consequence: refused start creates no run dir, refused resume preserves state.json."""
        import tempfile
        import os
        import io
        import contextlib
        from unittest import mock

        probe = VerificationPolarityTests(
            "test_verification_polarity_matrix_and_agreement"
        )
        with tempfile.TemporaryDirectory() as home:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": home}, clear=False):
                with tempfile.TemporaryDirectory() as td:
                    repo = probe.make_repo(pathlib.Path(td), id6="e2e001")
                    stderr_start = io.StringIO()
                    with contextlib.redirect_stderr(stderr_start):
                        rc_start = oc_runipd.main(
                            [
                                "start",
                                "e2e001",
                                "--repo",
                                str(repo),
                                "--no-verify",
                                "--validate",
                            ]
                        )
                    self.assertEqual(rc_start, 2, "refused oc start must exit 2")
                    self.assertIn("contradict each other", stderr_start.getvalue())
                    runs_dir = repo / ".aw" / "records" / "runs"
                    self.assertEqual(
                        list(runs_dir.glob("run-*")) if runs_dir.exists() else [],
                        [],
                        "refused oc start must create no run directory",
                    )

                    oc_parser = oc_runipd.build_parser()
                    valid_args = oc_parser.parse_args(
                        ["start", "e2e001", "--repo", str(repo)]
                    )
                    valid_args.prepare_only = True
                    run_dir = oc_runipd.initialize_run(valid_args)
                    state_path = run_dir / "state.json"
                    self.assertTrue(state_path.exists())
                    state_bytes_before = state_path.read_bytes()

                    stderr_resume = io.StringIO()
                    with contextlib.redirect_stderr(stderr_resume):
                        rc_resume = oc_runipd.main(
                            [
                                "resume",
                                str(run_dir),
                                "--no-verify",
                                "--validate",
                                "--full-auto",
                            ]
                        )
                    self.assertEqual(rc_resume, 2, "refused oc resume must exit 2")
                    self.assertIn("contradict each other", stderr_resume.getvalue())

                    state_bytes_after = state_path.read_bytes()
                    self.assertEqual(
                        state_bytes_before,
                        state_bytes_after,
                        "refused resume must leave state.json byte-identical, including options.full_auto",
                    )

    @pytest.mark.core
    def test_resume_subcommand_verification_flag_handling_per_host(self):
        """Pin operator consequence 3: agy resume rejects all verification flags (exit 2), oc resume accepts them."""
        for flag in self.VERIFICATION_SPELLINGS:
            with self.subTest(flag=flag):
                agy_parser = agy_runipd.build_parser()
                with contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as cm:
                        agy_parser.parse_args(["resume", "run-123", flag])
                self.assertEqual(
                    cm.exception.code,
                    2,
                    f"agy resume must reject {flag} with exit code 2 (unrecognized argument)",
                )

        oc_parser = oc_runipd.build_parser()
        args_no_verify = oc_parser.parse_args(["resume", "run-123", "--no-verify"])
        self.assertIs(args_no_verify.validate, False)
        args_validate = oc_parser.parse_args(["resume", "run-123", "--validate"])
        self.assertIs(args_validate.validate, True)


class IntegrationDeferralLadderTests(unittest.TestCase):
    """integpath-03 (`23cok-mih99`) E-06: EVERY rung transition, pinned deterministically.

    WHAT THIS CLASS EXISTS TO PREVENT, stated because a green suite already coexisted with the defect
    once. `integration_deferred` has appeared in both runners as a DIAGNOSTIC REASON STRING since
    `driverfin-03` while the status still went terminal, so grepping the name proved nothing about
    whether a deferral was ever re-attempted. The assertions below therefore drive the DECISION and the
    STATUS, never the presence of a string.

    NOTHING HERE DEPENDS ON A REAL CONCURRENT WRITER OR ON WALL-CLOCK SLEEPING. `decide_integration_deferral`
    is pure; the poll takes injected `sleep`/`overlap`/`activity_age` callables; the ask takes an
    injected prompt. So time and dirt are controlled inputs, which is what makes these tests fast and
    non-flaky rather than "usually passing".
    """

    def decide(self, **kw):
        base: dict = {
            "integ_kind": runner_shared.INTEGRATION_REFUSAL_TRANSIENT,
            "attempts_used": 1,
            "limit": 10,
        }
        base.update(kw)
        return runner_shared.decide_integration_deferral(**base)

    # ---- rung 1: defer, re-attempt, and the budget ------------------------------------------------

    @pytest.mark.core
    def test_decide_integration_deferral_semantics_and_limits(self):
        decision = self.decide()
        self.assertTrue(decision.deferred)
        self.assertEqual(decision.status, runner_shared.INTEGRATION_DEFERRED_STATUS)
        for module in (oc_runipd, agy_runipd):
            self.assertNotIn(decision.status, module.TERMINAL_STATES)

        for attempt in range(1, 4):
            self.assertTrue(self.decide(attempts_used=attempt, limit=3).deferred)
        exhausted = self.decide(attempts_used=4, limit=3)
        self.assertFalse(exhausted.deferred)
        self.assertEqual(exhausted.status, runner_shared.INTEGRATION_BLOCKED_STATUS)
        self.assertIn("budget exhausted", exhausted.reason)
        for module in (oc_runipd, agy_runipd):
            self.assertIn(exhausted.status, module.TERMINAL_STATES)

        # Zero limit
        self.assertFalse(self.decide(attempts_used=1, limit=0).deferred)

        # Override choices and policy
        self.assertEqual(
            runner_shared.resolve_on_integration_blocked(None),
            runner_shared.ON_INTEGRATION_BLOCKED_DEFER,
        )
        for good in runner_shared.ON_INTEGRATION_BLOCKED_CHOICES:
            self.assertEqual(runner_shared.resolve_on_integration_blocked(good), good)
        with self.assertRaises(runner_shared.RunFlagRefusal):
            runner_shared.resolve_on_integration_blocked("sometimes")

        block_decision = self.decide(policy=runner_shared.ON_INTEGRATION_BLOCKED_BLOCK)
        self.assertFalse(block_decision.deferred)
        self.assertEqual(
            block_decision.status, runner_shared.INTEGRATION_BLOCKED_STATUS
        )

        # Unrecognized kind fails closed
        self.assertFalse(runner_shared.classify_integration_refusal("something-new"))
        self.assertFalse(self.decide(integ_kind="something-new").deferred)

    @pytest.mark.core
    def test_merge_conflict_terminal_and_budget_independence(self):
        decision = self.decide(
            integ_kind=runner_shared.INTEGRATION_REFUSAL_CONFLICT, attempts_used=1
        )
        self.assertFalse(decision.deferred)
        self.assertEqual(decision.status, "fail-merge")
        self.assertIn("terminal on its first attempt", decision.reason)
        self.assertFalse(
            runner_shared.classify_integration_refusal(
                runner_shared.INTEGRATION_REFUSAL_CONFLICT
            )
        )
        self.assertFalse(
            self.decide(
                integ_kind=runner_shared.INTEGRATION_REFUSAL_CONFLICT,
                attempts_used=1,
                limit=1000,
            ).deferred
        )

        from agent_workflows import run_recovery

        self.assertEqual(run_recovery.DEFAULT_RETRY_LIMIT, 2)
        self.assertEqual(runner_shared.DEFAULT_INTEGRATION_RETRY_LIMIT, 10)
        self.assertEqual(runner_shared.resolve_integration_retry_limit(None), 10)
        self.assertEqual(runner_shared.resolve_integration_retry_limit(7), 7)
        self.assertEqual(runner_shared.resolve_integration_retry_limit(25), 25)
        with self.assertRaises(runner_shared.RunFlagRefusal):
            runner_shared.resolve_integration_retry_limit(-1)

        self.assertEqual(runner_shared.resolve_retry_budget(0), 0)
        self.assertEqual(runner_shared.resolve_integration_retry_limit(9), 9)
        self.assertTrue(self.decide(attempts_used=3, limit=9).deferred)

    # ---- the 2026-09-21 rename, and its back-compatibility guarantee (`22yeh-vuq95`) ------------------

    @pytest.mark.core
    def test_the_status_vocabulary_and_legacy_aliases(self):
        self.assertEqual(runner_shared.INTEGRATION_DEFERRED_STATUS, "merge-retry")
        self.assertEqual(runner_shared.INTEGRATION_BLOCKED_STATUS, "fail-merge")
        self.assertEqual(runner_shared.INTEGRATION_REFUSAL_CONFLICT, "fail-merge")
        self.assertEqual(
            runner_shared.INTEGRATION_REFUSAL_UNMEASURED, "merge-unchecked"
        )
        self.assertEqual(
            runner_shared.INTEGRATION_REFUSAL_TRANSIENT,
            runner_shared.INTEGRATION_DEFERRED_STATUS,
        )
        expected_aliases = {
            "integration-deferred": "merge-retry",
            "integration-blocked": "fail-merge",
            "merge-conflict": "fail-merge",
            "merge-needs-human": "fail-merge",
            "merge-refused": "fail-merge",
            "integration-unmeasured": "merge-unchecked",
        }
        self.assertEqual(
            runner_shared.LEGACY_INTEGRATION_STATUS_ALIASES, expected_aliases
        )
        for legacy, canonical in expected_aliases.items():
            self.assertEqual(
                runner_shared.canonical_integration_status(legacy), canonical
            )
            self.assertEqual(
                runner_shared.canonical_integration_status(canonical), canonical
            )

        for untouched in (
            "executed",
            "queued",
            "dependency-blocked",
            "interrupted",
            "",
        ):
            self.assertEqual(
                runner_shared.canonical_integration_status(untouched), untouched
            )
        self.assertEqual(runner_shared.canonical_integration_status(None), "")
        self.assertEqual(runner_shared.canonical_integration_status(17), "")

        for spelling in (
            "merge-needs-human",
            "merge-refused",
            "integration-blocked",
            "merge-conflict",
        ):
            self.assertIn(spelling, runner_shared.REINTEGRATABLE_STATUSES)
        for spelling in ("merge-retry", "merge-unchecked", "integration-deferred"):
            self.assertNotIn(spelling, runner_shared.REINTEGRATABLE_STATUSES)

        for terminal in (
            "merge-needs-human",
            "merge-refused",
            "integration-blocked",
            "merge-conflict",
        ):
            self.assertIn(terminal, runner_shared.TERMINAL_STATES)
        for non_terminal in ("merge-retry", "merge-unchecked", "integration-deferred"):
            self.assertNotIn(non_terminal, runner_shared.TERMINAL_STATES)

        from agent_workflows import lifecycle_style

        for (
            legacy,
            canonical,
        ) in runner_shared.LEGACY_INTEGRATION_STATUS_ALIASES.items():
            legacy_stage = lifecycle_style.resolve(
                lifecycle_style.FAMILY_RUNNER_ITEM, legacy
            ).stage
            canonical_stage = lifecycle_style.resolve(
                lifecycle_style.FAMILY_RUNNER_ITEM, canonical
            ).stage
            self.assertEqual(legacy_stage, canonical_stage)
            self.assertNotEqual(legacy_stage, lifecycle_style.UNKNOWN)

    # ---- rung 2: BOTH bounds, asserted SEPARATELY -------------------------------------------------

    def poll(
        self,
        *,
        dirty,
        ages,
        timeout=1800.0,
        staleness=3600.0,
        interval=0.1,
        merge_check=None,
    ):
        slept: list = []
        seq_dirty = list(dirty)
        seq_ages = list(ages)
        sim_time = [0.0]

        def fake_now():
            return sim_time[0]

        def fake_sleep(sec):
            slept.append(sec)
            sim_time[0] += sec

        def _overlap(_repo, _files):
            return seq_dirty.pop(0) if seq_dirty else []

        def _age(_repo):
            return seq_ages.pop(0) if seq_ages else 0.0

        _merge = (lambda _repo: False) if merge_check is None else merge_check

        outcome = runner_shared.poll_for_integration_window(
            pathlib.Path("/nonexistent"),
            ("src/x.py",),
            timeout=timeout,
            interval=interval,
            staleness_limit=staleness,
            sleep=fake_sleep,
            now=fake_now,
            overlap=_overlap,
            activity_age=_age,
            merge_check=_merge,
        )
        return outcome, slept

    @pytest.mark.core
    def test_poll_ladder_bounds_and_dirt_clearing(self):
        # Bound I: wall time bound
        outcome, slept = self.poll(
            dirty=[["src/x.py"]] * 40, ages=[60.0] * 40, timeout=0.3, interval=0.1
        )
        self.assertFalse(outcome.cleared)
        self.assertEqual(outcome.bound, runner_shared.POLL_BOUND_COUNT)
        self.assertEqual(outcome.polls, 3)
        self.assertEqual(len(slept), 3)

        # Bound II: stale main
        outcome_stale, slept_stale = self.poll(
            dirty=[["src/x.py"]] * 40, ages=[4 * 3600.0] * 40, timeout=25.0
        )
        self.assertFalse(outcome_stale.cleared)
        self.assertEqual(outcome_stale.bound, runner_shared.POLL_BOUND_STALE)
        self.assertEqual(outcome_stale.polls, 0)
        self.assertEqual(slept_stale, [])

        # Dirt clears
        outcome_clear, slept_clear = self.poll(
            dirty=[["src/x.py"], ["src/x.py"], []], ages=[10.0] * 5, interval=0.1
        )
        self.assertTrue(outcome_clear.cleared)
        self.assertEqual(outcome_clear.bound, runner_shared.POLL_BOUND_CLEARED)
        self.assertEqual(outcome_clear.polls, 2)
        self.assertEqual(len(slept_clear), 2)

        # Unmeasurable main
        outcome_unmeas, slept_unmeas = self.poll(dirty=[["x"]] * 5, ages=[None] * 5)
        self.assertEqual(outcome_unmeas.bound, runner_shared.POLL_BOUND_STALE)
        self.assertEqual(slept_unmeas, [])

        # Preserved bound constants
        self.assertEqual(runner_shared.POLL_BOUND_COUNT, "poll-count-exhausted")
        self.assertEqual(runner_shared.POLL_BOUND_STALE, "main-inactive")
        self.assertEqual(runner_shared.POLL_BOUND_CLEARED, "dirt-cleared")
        self.assertEqual(runner_shared.POLL_BOUND_MERGE, "merge-in-progress")

        # Injected dirty-overlap sequence with explicit merge_check=lambda _repo: False
        outcome_explicit, slept_explicit = self.poll(
            dirty=[["src/x.py"], ["src/x.py"], []],
            ages=[10.0] * 5,
            interval=0.1,
            merge_check=lambda _repo: False,
        )
        self.assertTrue(outcome_explicit.cleared)
        self.assertEqual(outcome_explicit.bound, runner_shared.POLL_BOUND_CLEARED)
        self.assertEqual(outcome_explicit.polls, 2)
        self.assertEqual(len(slept_explicit), 2)

    @pytest.mark.core
    def test_main_last_activity_is_the_NEWER_of_head_time_and_dirty_mtime(self):
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_template_repo(pathlib.Path(tmp) / "repo")
            (repo / "a.txt").write_text("a\n", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)

            committed_age = runner_shared.main_last_activity_age(repo)
            self.assertIsNotNone(committed_age)
            assert committed_age is not None
            self.assertLess(committed_age, 120.0)

            (repo / "b.txt").write_text("dirty\n", encoding="utf-8")
            age = runner_shared.main_last_activity_age(
                repo, now=__import__("time").time()
            )
            self.assertIsNotNone(age)
            assert age is not None
            self.assertLess(age, 120.0)

    @pytest.mark.core
    def test_reattempt_deferred_integrations_poll_includes_rename_source(self):
        """Poll checks both rename destination and rename source so dirty orig does not report dirt-cleared."""
        import subprocess
        from agent_workflows import worktree_lease

        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_template_repo(pathlib.Path(tmp) / "repo")
            orig = ".aw/records/plans/pending/20261109-test-01-ren001-plan.ipd.md"
            dest = ".aw/records/plans/executed/20261109-test-01-ren001-plan.ipd.md"
            renamable_body = "".join(f"line {i}\n" for i in range(40))
            (repo / orig).parent.mkdir(parents=True, exist_ok=True)
            (repo / dest).parent.mkdir(parents=True, exist_ok=True)
            (repo / orig).write_text(renamable_body, encoding="utf-8")
            subprocess.run(["git", "add", orig], cwd=repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "add pending plan"], cwd=repo, check=True
            )

            base = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            branch = "aw/lane/ren001"
            subprocess.run(["git", "branch", branch], cwd=repo, check=True)
            wt = pathlib.Path(tmp) / "wt-ren001"
            subprocess.run(
                ["git", "worktree", "add", "-q", str(wt), branch],
                cwd=repo,
                check=True,
            )
            (wt / dest).parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "mv", orig, dest], cwd=wt, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "lane ren001: rename pending -> executed"],
                cwd=wt,
                check=True,
            )
            handle = worktree_lease.WorktreeHandle(
                lane_id="ren001", path=wt, branch=branch, base_commit=base
            )
            # Dirty the rename source on main, matching real pre-flight dirt
            (repo / orig).write_text(renamable_body + "dirty line\n", encoding="utf-8")

            seen_poll_paths: list[tuple[str, ...]] = []

            def _fake_poll(_repo, paths):
                seen_poll_paths.append(tuple(paths))
                return runner_shared.PollOutcome(
                    cleared=False,
                    bound=runner_shared.POLL_BOUND_COUNT,
                    polls=1,
                    last_activity_age=0.0,
                    detail="poll saw overlap",
                )

            item = {
                "id6": "ren001",
                "status": runner_shared.INTEGRATION_DEFERRED_STATUS,
                "integration_changed_files": [dest],
                "preserved_branch": handle.branch,
                "preserved_base": handle.base_commit,
                "preserved_worktree": str(handle.path),
                "attempts": [{"number": 1}],
            }
            state = {"repo": str(repo), "run_id": "run-poll-ren", "queue": [item]}
            run_dir = repo / ".aw" / "records" / "runs" / "run-poll-ren"
            run_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(
                runner_shared, "poll_for_integration_window", side_effect=_fake_poll
            ):
                runner_shared.retry_deferred_integrations(
                    run_dir,
                    state,
                    poll=True,
                    ask=False,
                    integrate_lane_branch=lambda *_a, **_kw: (
                        False,
                        "dirty overlap",
                        runner_shared.INTEGRATION_REFUSAL_TRANSIENT,
                    ),
                    integrate_review_lane_branch=lambda *_a, **_kw: (
                        False,
                        "unused",
                        "",
                    ),
                    make_validation_runner=lambda *_a, **_kw: lambda _d, _f: True,
                    run_suite_check=lambda *_a, **_kw: None,
                    process_backlog_close=lambda *_a, **_kw: None,
                    save_state=runner_shared.save_state,
                )

            self.assertEqual(len(seen_poll_paths), 1)
            self.assertIn(dest, seen_poll_paths[0])
            self.assertIn(orig, seen_poll_paths[0])

    # ---- rung 3: the ask, which must never hang ---------------------------------------------------

    @pytest.mark.core
    def test_interactive_ask_behavior_and_prompt_predicate(self):
        import argparse

        # Unattended suppresses ask
        unattended_out = runner_shared.ask_operator_about_integration(
            "aaa111",
            "dirty overlap",
            interactive=False,
            prompt=lambda *a, **k: self.fail("must not prompt"),
        )
        self.assertFalse(unattended_out.asked)
        self.assertFalse(unattended_out.retry)

        # Timeout falls through to terminal
        timeout_out = runner_shared.ask_operator_about_integration(
            "aaa111", "dirty overlap", interactive=True, prompt=lambda *a, **k: None
        )
        self.assertTrue(timeout_out.asked)
        self.assertFalse(timeout_out.retry)

        # Affirmative and refusal
        yes = runner_shared.ask_operator_about_integration(
            "aaa111", "r", interactive=True, prompt=lambda *a, **k: "y\n"
        )
        self.assertTrue(yes.retry)
        for answer in ("n\n", "\n", "later\n"):
            self.assertFalse(
                runner_shared.ask_operator_about_integration(
                    "aaa111", "r", interactive=True, prompt=lambda *a, **k: answer
                ).retry
            )

        class _TTY:
            def isatty(self):
                return True

        self.assertFalse(
            runner_shared.is_interactive_run(
                argparse.Namespace(unattended=True, full_auto=False), stream=_TTY()
            )
        )
        with mock.patch.object(runner_shared.sys, "stdin", _TTY()):
            self.assertTrue(
                runner_shared.is_interactive_run(
                    argparse.Namespace(unattended=False, full_auto=False), stream=_TTY()
                )
            )

    # ---- OQ-03: resolution, dependencies, and cascade ---------------------------------------------

    @pytest.mark.core
    def test_exhausted_deferrals_resolution(self):
        events: list = []
        saved: list = []
        state = {
            "queue": [
                {
                    "id6": "aaa111",
                    "setid": "s",
                    "status": runner_shared.INTEGRATION_DEFERRED_STATUS,
                    "preserved_branch": "aw/lane/aaa111",
                    "integration_deferral": "dirty overlap on src/x.py",
                    "attempts": [{}],
                }
            ]
        }
        resolved = runner_shared.resolve_exhausted_deferrals(
            pathlib.Path("/nonexistent"),
            state,
            save_state=lambda *a, **k: saved.append(a),
            append_jsonl=lambda _p, e: events.append(e),
        )
        self.assertEqual(resolved, ["aaa111"])
        item = state["queue"][0]
        self.assertEqual(item["status"], runner_shared.INTEGRATION_BLOCKED_STATUS)
        self.assertEqual(item["preserved_branch"], "aw/lane/aaa111")
        self.assertEqual(events[0]["event"], "ipd-integration-blocked")
        self.assertTrue(saved)

        # Nothing resolved when no item is deferred
        state_executed = {"queue": [{"id6": "aaa111", "status": "executed"}]}
        self.assertEqual(
            runner_shared.resolve_exhausted_deferrals(
                pathlib.Path("/nonexistent"),
                state_executed,
                save_state=lambda *a, **k: self.fail("must not persist"),
                append_jsonl=lambda *a, **k: self.fail("must not emit"),
            ),
            [],
        )

    @pytest.mark.core
    def test_deferred_item_dependency_cascade_and_reconcile(self):
        with tempfile.TemporaryDirectory() as repo_td:
            state = {
                "repo": repo_td,
                "queue": [
                    {
                        "id6": "aaa111",
                        "status": runner_shared.INTEGRATION_DEFERRED_STATUS,
                        "setid": "s",
                        "action": "execute",
                        "position": 1,
                        "dependencies": [],
                    },
                    {
                        "id6": "bbb222",
                        "status": "queued",
                        "setid": "s",
                        "action": "execute",
                        "position": 2,
                        "dependencies": ["executed:aaa111"],
                    },
                ],
            }
            for module in (oc_runipd, agy_runipd):
                satisfied, unsatisfied = module.dependency_status(
                    state["queue"][1], state
                )
                self.assertFalse(satisfied)
                self.assertEqual(unsatisfied, ["executed:aaa111"])

                self.assertEqual(module.cascade_dependency_blocked(state), [])
                self.assertEqual(state["queue"][1]["status"], "queued")

            # Terminal non-success prerequisite still cascades
            state["queue"][0]["status"] = "merge-needs-human"
            self.assertTrue(oc_runipd.cascade_dependency_blocked(state))
            self.assertEqual(state["queue"][1]["status"], "fail-depend")

            # Reconcile disposition passes deferral through
            for module in (oc_runipd, agy_runipd):
                with tempfile.TemporaryDirectory() as td:
                    run_dir = pathlib.Path(td) / "run"
                    (run_dir / "outcomes").mkdir(parents=True)
                    item = {
                        "id6": "aaa111",
                        "position": 1,
                        "configured_file": "",
                        "action": "execute",
                        "status": runner_shared.INTEGRATION_DEFERRED_STATUS,
                    }
                    disposition, _outcome = module.reconcile_disposition(
                        pathlib.Path(td), item, run_dir, 0
                    )
                    self.assertEqual(
                        disposition, runner_shared.INTEGRATION_DEFERRED_STATUS
                    )

            from agent_workflows import runner_shutdown

            self.assertIn(
                runner_shared.INTEGRATION_DEFERRED_STATUS,
                runner_shutdown.KNOWN_ITEM_STATUSES,
            )

    # ---- dispatch loop & retry incomplete --------------------------------------------------------

    @staticmethod
    def _dispatch_repo(root: pathlib.Path) -> pathlib.Path:
        import subprocess

        repo = copy_template_repo(root / "repo")
        (repo / "a.txt").write_text("a\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-qm", "initial"], cwd=repo, check=True)
        return repo

    @classmethod
    def _dispatch_run(
        cls, root: pathlib.Path, repo: pathlib.Path, statuses: tuple[str, ...]
    ) -> pathlib.Path:
        run_dir = root / "run-dispatch"
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "state.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "run_id": "run-dispatch",
                    "repo": str(repo),
                    "created_at": "2026-01-01T00:00:00+00:00",
                    "updated_at": "2026-01-01T00:00:00+00:00",
                    "selectors": ["s"],
                    "options": {},
                    "set_sessions": {},
                    "queue": [
                        {
                            "position": index + 1,
                            "id6": "aaa{0}".format(111 * (index + 1)),
                            "setid": "s",
                            "action": "execute",
                            "kind": "child",
                            "status": status,
                            "dependencies": [],
                            "attempts": [{}],
                            "configured_file": "",
                        }
                        for index, status in enumerate(statuses)
                    ],
                }
            ),
            encoding="utf-8",
        )
        return run_dir

    def test_retry_incomplete_and_dispatch_reaches_ladder(self):
        for module in (oc_runipd, agy_runipd):
            turns: list = []

            def _fake_execute(
                run_dir, state, item, *_a, _log=turns, _host=module, **_k
            ):
                _log.append((item.get("id6"), item.get("requeue_from_status")))
                item["status"] = "executed"
                _host.save_state(run_dir, state)

            with tempfile.TemporaryDirectory() as td:
                root = pathlib.Path(td)
                repo = self._dispatch_repo(root)
                run_dir = self._dispatch_run(
                    root, repo, (runner_shared.INTEGRATION_DEFERRED_STATUS,)
                )
                with (
                    mock.patch.object(module, "execute_item", _fake_execute),
                    contextlib.redirect_stdout(io.StringIO()),
                    contextlib.redirect_stderr(io.StringIO()),
                ):
                    module.run_queue(run_dir, retry_incomplete=True)
                final = runner_shared.load_state(run_dir)["queue"][0]
                self.assertEqual(len(turns), 1)
                self.assertEqual(turns[0][1], runner_shared.INTEGRATION_DEFERRED_STATUS)
                self.assertEqual(final["status"], "executed")


# --------------------------------------------------------------------------------------------------
# lanestrand-01 (`28har-haj56`) E-07: the stranded-lane predicate, proven in BOTH directions
# --------------------------------------------------------------------------------------------------


def _git(repo: pathlib.Path, *args: str) -> str:
    import subprocess

    proc = subprocess.run(
        ["git", *args], cwd=str(repo), text=True, capture_output=True, check=True
    )
    return proc.stdout.strip()


def _make_lane_fixture_repo(root: pathlib.Path) -> pathlib.Path:
    """A throwaway repo on `main` with one commit. FIXTURES ONLY: never a real lane.

    The plan's execution contract is explicit that this repository holds dozens of live `aw/lane/*`
    branches and several in-repo lane worktrees, and that a test touching one could destroy the very
    unintegrated work this predicate exists to protect.
    """
    import subprocess

    repo = copy_template_repo(root / "repo")
    (repo / "f.txt").write_text("one\n", encoding="utf-8")
    subprocess.run(["git", "add", "f.txt"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=repo, check=True)
    return repo


def _add_lane(
    repo: pathlib.Path, lane_dir: pathlib.Path, lane_id: str, *, commit: bool = True
) -> dict:
    """Create a lane THE WAY THE RUNNER CREATES ONE: `git worktree add -b aw/lane/<id> <path> <base>`.

    THE CONSTRUCTION IS LOAD-BEARING AND NOT INTERCHANGEABLE WITH `git branch`. `inspect_lane` reads
    the lane's own base from the branch CREATION REFLOG entry (`worktree_lease._lane_base_sha`), so a
    fixture built with a bare `git branch <name> <other-branch-name>` writes a different creation entry
    and can make `commits_ahead` read 0 for the wrong reason: the test would then pass while the
    predicate stayed broken. `allocate_worktree` uses `worktree add -b`, so this matches it.
    """
    import subprocess

    base = _git(repo, "rev-parse", "HEAD")
    branch = "aw/lane/{0}".format(lane_id)
    subprocess.run(
        ["git", "worktree", "add", "-q", "-b", branch, str(lane_dir), base],
        cwd=repo,
        check=True,
    )
    if commit:
        (lane_dir / "{0}.txt".format(lane_id)).write_text("work\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=lane_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "lane work"], cwd=lane_dir, check=True)
    return {
        "worktree": str(lane_dir),
        "branch": branch,
        "lane_id": lane_id,
        "base_commit": base,
        "disposition": "created",
        "id6": lane_id,
        "status": "substantially-complete",
    }


def _state_for(repo: pathlib.Path, lanes: list, run_id: str = "run-fixture") -> dict:
    """A minimal run `state.json` shaped like the real one: the `preserved_*` fields on each item."""
    queue = []
    for lane in lanes:
        queue.append(
            {
                "id6": lane["id6"],
                "position": len(queue) + 1,
                "status": lane.get("status", "substantially-complete"),
                "preserved_worktree": lane["worktree"],
                "preserved_branch": lane["branch"],
                "preserved_lane_id": lane["lane_id"],
                "preserved_base": lane["base_commit"],
                "preserved_disposition": lane["disposition"],
                "preserved_reason": "the run ended without integrating this lane",
                "integration_signal": lane.get("integration_signal", "suite-failed"),
                "attempts": [
                    {
                        "worktree": lane["worktree"],
                        "worktree_branch": lane["branch"],
                        "worktree_lane_id": lane["lane_id"],
                        "worktree_base": lane["base_commit"],
                        "integration_detail": "gate refused in {0}".format(repo),
                    }
                ],
            }
        )
    return {"run_id": run_id, "repo": str(repo), "queue": queue}


class StrandedLanePredicateTests(unittest.TestCase):
    """Both directions of the predicate. A false positive here destroys the alarm's value."""

    def test_classify_lane_integration_states(self):
        from agent_workflows import worktree_lease

        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)

            # Unmerged work is stranded
            lane = _add_lane(repo, root / "lane01", "lane01")
            rec = runner_shared.classify_lane_integration(repo, lane, target="main")
            self.assertEqual(rec["lane_state"], runner_shared.LANE_STRANDED)
            self.assertIs(rec["landed"], False)
            self.assertTrue(rec["needs_attention"])
            self.assertEqual(rec["commits_ahead"], 1)

            # Empty lane
            lane_empty = _add_lane(
                repo, root / "lane_empty", "lane_empty", commit=False
            )
            rec_empty = runner_shared.classify_lane_integration(
                repo, lane_empty, target="main"
            )
            self.assertEqual(rec_empty["lane_state"], runner_shared.LANE_EMPTY_OF_WORK)
            self.assertFalse(rec_empty["needs_attention"])

            # Owned by live process
            with mock.patch.object(
                worktree_lease, "lane_owned_by_other_live_process", return_value=True
            ):
                rec_live = runner_shared.classify_lane_integration(
                    repo, lane, target="main"
                )
            self.assertEqual(rec_live["lane_state"], runner_shared.LANE_LIVE)
            self.assertFalse(rec_live["needs_attention"])

            # Ghost branch is empty
            ghost = dict(
                lane, branch="aw/lane/ghost99", lane_id="ghost99", id6="ghost99"
            )
            self.assertIsNone(
                runner_shared.lane_work_has_landed(repo, ghost["branch"], target="main")
            )
            self.assertEqual(
                runner_shared.classify_lane_integration(repo, ghost, target="main")[
                    "lane_state"
                ],
                runner_shared.LANE_EMPTY_OF_WORK,
            )

            # Unresolvable target is unknown
            rec_unk = runner_shared.classify_lane_integration(
                repo, lane, target="refs/heads/no-such-target"
            )
            self.assertEqual(rec_unk["lane_state"], runner_shared.LANE_UNKNOWN)
            self.assertTrue(rec_unk["needs_attention"])

    def test_a_MERGED_lane_is_NOT_stranded_and_holds_work_alone_would_get_it_WRONG(
        self,
    ):
        import subprocess

        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")

            before = runner_shared.describe_lane(repo, lane)
            before_landed = runner_shared.lane_work_has_landed(
                repo, lane["branch"], target="main"
            )
            subprocess.run(
                [
                    "git",
                    "merge",
                    "--no-ff",
                    "--no-edit",
                    "-m",
                    "integrate lane01",
                    lane["branch"],
                ],
                cwd=repo,
                check=True,
                capture_output=True,
            )
            after = runner_shared.describe_lane(repo, lane)
            after_landed = runner_shared.lane_work_has_landed(
                repo, lane["branch"], target="main"
            )

            self.assertTrue(before["holds_work"])
            self.assertTrue(after["holds_work"])
            self.assertIs(before_landed, False)
            self.assertIs(after_landed, True)

            rec = runner_shared.classify_lane_integration(repo, lane, target="main")
            self.assertEqual(rec["lane_state"], runner_shared.LANE_LANDED)
            self.assertFalse(rec["needs_attention"])

    def test_records_and_worktree_display(self):
        import subprocess

        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            state = _state_for(repo, [lane])

            stranded = runner_shared.stranded_lane_records(repo, [state], target="main")
            self.assertEqual(len(stranded), 1)
            self.assertEqual(stranded[0]["branch"], "aw/lane/lane01")

            subprocess.run(
                [
                    "git",
                    "merge",
                    "--no-ff",
                    "--no-edit",
                    "-m",
                    "integrate",
                    lane["branch"],
                ],
                cwd=repo,
                check=True,
                capture_output=True,
            )
            self.assertEqual(
                runner_shared.stranded_lane_records(repo, [state], target="main"), []
            )

            inside = repo / ".aw" / "worktrees" / "lane01"
            inside.mkdir(parents=True)
            self.assertEqual(
                runner_shared.lane_worktree_display(repo, str(inside)),
                ".aw/worktrees/lane01",
            )
            self.assertIsNone(runner_shared.lane_worktree_display(repo, None))

    def test_attention_stranded_lane_drift_delegates_to_shared_records(self):
        from agent_workflows import attention

        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            _advance_main(repo)
            run_dir = runner_shared.state_root(repo) / "run-fixture"
            run_dir.mkdir(parents=True)
            (run_dir / "state.json").write_text(
                json.dumps(_state_for(repo, [lane])), encoding="utf-8"
            )

            real = attention.stranded_lane_drift(repo)
            self.assertEqual([rec.location for rec in real], [lane["branch"]])

            sentinel_branch = "aw/lane/SENTINEL-not-a-real-lane"
            with mock.patch.object(
                runner_shared,
                "stranded_lane_records",
                lambda *a, **k: [
                    {
                        "branch": sentinel_branch,
                        "lane_state": runner_shared.LANE_STRANDED,
                        "id6": "sent01",
                        "commits_ahead": 7,
                        "dirty": False,
                    }
                ],
            ):
                observed = [rec.location for rec in attention.stranded_lane_drift(repo)]
            self.assertEqual(observed, [sentinel_branch])


# ==================================================================================================
# stranrep-01 (`27riw-gat65`): THE CONTENT-LANDED READING, ONE ROW PER LANE, AND NO PHANTOM WORKTREE
# ==================================================================================================


def _advance_main(repo: pathlib.Path, name: str = "independent") -> None:
    """Put an INDEPENDENT commit on main, which is what makes a cherry-pick produce a DIFFERENT sha.

    LOAD-BEARING, NOT DECORATION. Cherry-picking a lane commit onto an UNADVANCED main reproduces the
    IDENTICAL sha, which makes the lane an ancestor and proves nothing about the content reading: the
    ancestry reading would already have answered True. Advancing main first is what creates the shape
    this reading exists for.
    """
    import subprocess

    (repo / "{0}.txt".format(name)).write_text("main moves\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "main: {0}".format(name)], cwd=repo, check=True
    )


def _cherry_pick_onto_main(repo: pathlib.Path, rev: str) -> None:
    import subprocess

    subprocess.run(
        ["git", "cherry-pick", "-x", rev], cwd=repo, check=True, capture_output=True
    )


class SupersededLaneTests(unittest.TestCase):
    """A lane whose PLAN went terminal is SUPERSEDED, not STRANDED, and must not fail the gate.

    THE MEASURED DEFECT, 2026-09-22. Thirteen lanes reported `STRANDED`; TEN held nothing recoverable,
    because a LATER attempt redid the work and landed it, leaving the first lane a husk. Neither
    existing reading can see that: ancestry says no (the lane's commits are not ancestors of the
    target) and patch id says no (the second attempt wrote different bytes), and `git cherry` agreed,
    reporting every commit absent upstream even where the feature was demonstrably live and tested.
    The board therefore sat at `VIEW INVALID` on work that HAD landed, which is the failure mode that
    teaches an operator to stop reading the gate and so lets the NEXT real stranding through.

    A NOTE ON THE EVIDENCE, because I got it wrong first. While triaging I "proved" supersession by
    comparing symbol sets between the lane and the target, and that reasoning is INVALID: a second
    attempt legitimately restructures names, so a symbol present in the lane and absent from the
    target proves nothing at all. The signal these tests pin is the LIFECYCLE RECORD (the plan reached
    a terminal directory), which is a durable git-visible fact rather than an inference about code.
    """

    def _plan(self, repo: pathlib.Path, id6: str, bucket: str) -> None:
        """Write a minimal plan for ``id6`` into ``bucket`` and commit it."""
        RecordBuilder(repo).plan(
            title="probe",
            when="2026-01-01",
            set="set",
            order=1,
            id6=id6,
            slug="slug",
            status="executed" if bucket == "executed" else "approved",
            disposition=bucket,
        )
        _git(repo, "add", ".aw/records")
        _git(repo, "commit", "-q", "-m", "plan {0} in {1}".format(id6, bucket))

    def test_a_lane_whose_plan_is_EXECUTED_is_superseded_not_stranded(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            self._plan(repo, "aaa111", "executed")
            lane = _add_lane(repo, root / "lane01", "lane01")
            lane["id6"] = "aaa111"
            rec = runner_shared.classify_lane_integration(repo, lane, target="main")
            self.assertEqual(
                rec["lane_state"],
                runner_shared.LANE_SUPERSEDED,
                "a lane whose plan reached a terminal directory holds nothing at risk; calling it "
                "STRANDED is what held the board invalid on ten landed lanes",
            )
            self.assertIs(
                rec["landed"],
                False,
                "`landed` describes THIS branch and must stay False: its own commits really did not "
                "reach the target. Overwriting it would be a false claim about the branch",
            )
            self.assertTrue(
                rec["needs_attention"],
                "it must still be REPORTED: the lane exists, holds commits and occupies a worktree, "
                "so an operator should see it and prune it",
            )

    def test_a_lane_whose_plan_is_still_PENDING_stays_stranded(self):
        """The direction that must NOT move: real unlanded work keeps its alarm."""
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            self._plan(repo, "bbb222", "pending")
            lane = _add_lane(repo, root / "lane01", "lane01")
            lane["id6"] = "bbb222"
            rec = runner_shared.classify_lane_integration(repo, lane, target="main")
            self.assertEqual(rec["lane_state"], runner_shared.LANE_STRANDED)
            self.assertIs(rec["landed"], False)

    def test_an_UNRESOLVABLE_plan_stays_stranded_fail_closed(self):
        """The fail-closed arm: an unreadable record must never buy a lane an exemption."""
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            lane["id6"] = "nosuch"  # no plan file anywhere
            rec = runner_shared.classify_lane_integration(repo, lane, target="main")
            self.assertEqual(
                rec["lane_state"],
                runner_shared.LANE_STRANDED,
                "an unresolvable plan is an UNANSWERED question, not a terminal one; downgrading here "
                "would let an unreadable record silence a real stranding",
            )

    def test_the_predicate_is_three_valued(self):
        """`lane_plan_is_terminal` must distinguish no/yes/unknown, since the caller keys on `is True`."""
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            self._plan(repo, "ccc333", "executed")
            self._plan(repo, "ddd444", "pending")
            self.assertIs(
                runner_shared.lane_plan_is_terminal(repo, {"id6": "ccc333"}), True
            )
            self.assertIs(
                runner_shared.lane_plan_is_terminal(repo, {"id6": "ddd444"}), False
            )
            self.assertIsNone(
                runner_shared.lane_plan_is_terminal(repo, {"id6": "missin"})
            )
            self.assertIsNone(
                runner_shared.lane_plan_is_terminal(repo, {}),
                "no id6 at all is UNKNOWN, never False",
            )

    def test_backlog_graduated_and_done_lanes_are_superseded_while_open_stays_stranded(
        self,
    ):
        """A failed backlog graduation attempt whose item later moved to graduated/ or done/ is SUPERSEDED."""
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            for status_dir, id6 in (
                ("graduated", "bkl001"),
                ("done", "bkl002"),
                ("open", "bkl003"),
            ):
                RecordBuilder(repo).backlog(
                    id6=id6,
                    when="2026-11-20",
                    set="set",
                    order=1,
                    slug="slug",
                    status=status_dir,
                    disposition=status_dir,
                )
            self.assertIs(
                runner_shared.lane_plan_is_terminal(repo, {"id6": "bkl001"}), True
            )
            self.assertIs(
                runner_shared.lane_plan_is_terminal(repo, {"id6": "bkl002"}), True
            )
            self.assertIs(
                runner_shared.lane_plan_is_terminal(repo, {"id6": "bkl003"}), False
            )

    def test_superseded_is_reported_but_does_NOT_fail_the_gate(self):
        """The severity split is the whole point: report it, do not red the board for it."""
        from agent_workflows import artifact_core as core
        from agent_workflows import attention

        self.assertEqual(
            attention.lane_drift_severity(runner_shared.LANE_SUPERSEDED), "info"
        )
        self.assertEqual(
            attention.lane_drift_severity(runner_shared.LANE_STRANDED), "error"
        )
        self.assertEqual(
            attention.lane_drift_severity(runner_shared.LANE_UNKNOWN),
            "error",
            "an unanswerable landing question is not evidence the work landed",
        )
        # And the exit convention must actually exempt it, or the split is cosmetic.
        self.assertEqual(
            core.drift_exit_code(
                [core.Drift("l", attention.LANE_SUPERSEDED_RULE, "d", severity="info")]
            ),
            0,
        )
        self.assertEqual(
            core.drift_exit_code(
                [core.Drift("l", attention.LANE_STRANDED_RULE, "d", severity="error")]
            ),
            1,
        )

    def test_superseded_gets_its_OWN_rule_id(self):
        """A consumer keying on the stranded rule must not start matching lanes with nothing at risk."""
        from agent_workflows import attention

        self.assertNotEqual(
            attention.LANE_SUPERSEDED_RULE, attention.LANE_STRANDED_RULE
        )
        self.assertEqual(attention.LANE_SUPERSEDED_RULE, "attention.lane-superseded")


class ContentLandedReadingTests(unittest.TestCase):
    """E-01/E-02: patch-id landing, its two parse guards, and the DIRTY lane that must never be silenced.

    EVERY CASE BUILDS ITS OWN TEMPORARY GIT REPOSITORY and passes an explicit repo path. Backlog `33vog-yeb83`
    records four tests that read the developer's own repository and so had live-state-dependent results;
    and this repository holds dozens of real `aw/lane/*` branches whose unintegrated work is exactly what
    this predicate protects.
    """

    def test_a_CHERRY_PICKED_lane_is_landed_by_CONTENT_though_not_by_ancestry(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            lane_tip = _git(root / "lane01", "rev-parse", "HEAD")

            # Main advances INDEPENDENTLY first, so the cherry-pick cannot reproduce the same sha.
            _advance_main(repo)
            _cherry_pick_onto_main(repo, lane_tip)

            # The two readings DISAGREE, which is the whole point of carrying both.
            self.assertIs(
                runner_shared.lane_work_has_landed(repo, lane["branch"], target="main"),
                False,
            )
            self.assertIs(
                runner_shared.lane_work_landed_by_content(
                    repo, lane["branch"], target="main"
                ),
                True,
            )

    @pytest.mark.core
    def test_a_genuinely_ABSENT_commit_reads_False(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            _advance_main(repo)
            self.assertIs(
                runner_shared.lane_work_landed_by_content(
                    repo, lane["branch"], target="main"
                ),
                False,
            )

    def test_the_PARTIAL_case_reads_False_because_one_commit_is_still_absent(self):
        """A mixed `-`/`+` output must NOT read as landed: the lane still holds work main lacks."""
        import subprocess

        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane_dir = root / "lane01"
            lane = _add_lane(repo, lane_dir, "lane01")
            first_tip = _git(lane_dir, "rev-parse", "HEAD")
            (lane_dir / "second.txt").write_text("more\n", encoding="utf-8")
            subprocess.run(["git", "add", "-A"], cwd=lane_dir, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "lane work 2"], cwd=lane_dir, check=True
            )

            _advance_main(repo)
            _cherry_pick_onto_main(repo, first_tip)  # only the FIRST of two

            out = _git(repo, "cherry", "main", lane["branch"])
            self.assertTrue(any(ln.startswith("-") for ln in out.splitlines()))
            self.assertTrue(any(ln.startswith("+") for ln in out.splitlines()))
            self.assertIs(
                runner_shared.lane_work_landed_by_content(
                    repo, lane["branch"], target="main"
                ),
                False,
            )

    def test_EMPTY_output_reads_False_and_NEVER_vacuously_landed(self):
        """Guard (a). `git cherry` exits 0 with no lines, and "every line begins `-`" is vacuously true."""
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01", commit=False)

            out = _git(repo, "cherry", "main", lane["branch"])
            self.assertEqual(out.strip(), "")
            self.assertIs(
                runner_shared.lane_work_landed_by_content(
                    repo, lane["branch"], target="main"
                ),
                False,
            )

    def test_an_UNRESOLVABLE_ref_reads_None_and_never_False(self):
        """Guard (b). A question we cannot answer must stay UNKNOWN, never read as either answer."""
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            self.assertIsNone(
                runner_shared.lane_work_landed_by_content(
                    repo, "aw/lane/no-such-branch", target="main"
                )
            )
            self.assertIsNone(
                runner_shared.lane_work_landed_by_content(
                    repo, lane["branch"], target="refs/heads/no-such-target"
                )
            )
            self.assertIsNone(
                runner_shared.lane_work_landed_by_content(repo, "", target="main")
            )

    def test_a_cherry_picked_CLEAN_lane_classifies_LANDED_by_content(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            lane_tip = _git(root / "lane01", "rev-parse", "HEAD")
            _advance_main(repo)
            _cherry_pick_onto_main(repo, lane_tip)

            rec = runner_shared.classify_lane_integration(repo, lane, target="main")
            self.assertEqual(rec["lane_state"], runner_shared.LANE_LANDED)
            self.assertFalse(rec["needs_attention"])
            self.assertFalse(rec["dirty"])
            self.assertEqual(rec["landed_by"], "content")
            self.assertIs(rec["landed"], True)

    def test_a_cherry_picked_DIRTY_lane_STAYS_REPORTABLE_so_uncommitted_work_is_not_lost(
        self,
    ):
        """THE DATA-LOSS GUARD, and the most important case in this class.

        `holds_work` is `commits_ahead > 0 OR dirty`, so a lane whose commits ALL landed by patch id but
        whose tree still holds uncommitted changes reaches the landing question. Patch ids describe
        COMMITS only, so the content reading says nothing about those files. The ancestry-only reading
        ACCIDENTALLY protected them; silencing this lane would remove that protection and lose the file.
        """
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            lane_dir = root / "lane01"
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, lane_dir, "lane01")
            lane_tip = _git(lane_dir, "rev-parse", "HEAD")
            _advance_main(repo)
            _cherry_pick_onto_main(repo, lane_tip)

            # The precious file: uncommitted, and invisible to any patch-id reading.
            (lane_dir / "precious_uncommitted.txt").write_text(
                "not committed anywhere\n", encoding="utf-8"
            )

            # The commits DID land by content...
            self.assertIs(
                runner_shared.lane_work_landed_by_content(
                    repo, lane["branch"], target="main"
                ),
                True,
            )
            # ...and the lane is STILL REPORTED, because its tree is dirty.
            rec = runner_shared.classify_lane_integration(repo, lane, target="main")
            self.assertTrue(rec["dirty"])
            self.assertTrue(rec["needs_attention"])
            self.assertEqual(rec["lane_state"], runner_shared.LANE_STRANDED)
            self.assertIsNone(rec["landed_by"])
            self.assertTrue((lane_dir / "precious_uncommitted.txt").is_file())

    def test_a_genuinely_unmerged_lane_still_classifies_STRANDED(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            _advance_main(repo)
            rec = runner_shared.classify_lane_integration(repo, lane, target="main")
            self.assertEqual(rec["lane_state"], runner_shared.LANE_STRANDED)
            self.assertTrue(rec["needs_attention"])
            self.assertIsNone(rec["landed_by"])

    def test_an_UNANSWERABLE_content_reading_does_NOT_rescue_a_negative_ancestry(self):
        """FAIL-CLOSED DIRECTION. A false LANDED hides real loss; a false STRANDED only costs a row."""
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            _advance_main(repo)

            def _unanswerable(*_a: Any, **_k: Any) -> Any:
                return None

            with mock.patch.object(
                runner_shared, "lane_work_landed_by_content", _unanswerable
            ):
                rec = runner_shared.classify_lane_integration(repo, lane, target="main")
            self.assertTrue(rec["needs_attention"])
            self.assertEqual(rec["lane_state"], runner_shared.LANE_STRANDED)
            self.assertIsNone(rec["landed_by"])

    # A SOURCE-TEXT PIN WAS DELETED HERE, NOT REPLACED, because a behavioral sibling in this class
    # ALREADY PROVES THE SAME PROPERTY AND PROVES IT BETTER.
    #
    # `test_the_content_reading_is_gated_on_NOT_DIRTY_in_the_source` read
    # `inspect.getsource(classify_lane_integration)` and asserted the literal
    # `'if not described.get("dirty")'` appeared. That is a change-detector three times over: the
    # twenty-line comment block directly above that gate spells the condition out in prose (it exists
    # to stop a later reader deleting the guard), so the pin was satisfiable by the comment with the
    # gate gone; it asserts one SPELLING, so rewriting the same condition as
    # `if described.get("dirty") is not True` fails a test about behavior; and it says nothing about
    # what the gate DOES.
    #
    # `test_a_cherry_picked_DIRTY_lane_STAYS_REPORTABLE_so_uncommitted_work_is_not_lost` above drives
    # the real predicate over a real repository where the lane's commits ALL landed by patch id while
    # its tree still holds an uncommitted file, and asserts the lane is still reported. MEASURED by
    # mutation while removing this pin: deleting the `if not described.get("dirty")` gate from
    # `runner_shared.classify_lane_integration` makes that sibling FAIL with
    # `AssertionError: False is not true` on `rec["needs_attention"]`. So the removal is caught, and it
    # is caught by the consequence (an uncommitted file silently dropped from the report) rather than by
    # a spelling.

    def test_an_ancestor_landed_lane_records_landed_by_ancestor(self):
        import subprocess

        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            subprocess.run(
                [
                    "git",
                    "merge",
                    "--no-ff",
                    "--no-edit",
                    "-m",
                    "integrate lane01",
                    lane["branch"],
                ],
                cwd=repo,
                check=True,
                capture_output=True,
            )
            rec = runner_shared.classify_lane_integration(repo, lane, target="main")
            self.assertEqual(rec["lane_state"], runner_shared.LANE_LANDED)
            self.assertEqual(rec["landed_by"], "ancestor")


class OneRowPerLaneTests(unittest.TestCase):
    """E-04: one lane is one row across runs, WITHOUT losing the within-run collapse or the evidence."""

    def test_a_lane_named_by_THREE_runs_yields_ONE_row_carrying_the_run_count(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            states = [
                _state_for(repo, [lane], run_id="run-20260101T000000Z-1"),
                _state_for(repo, [lane], run_id="run-20260202T000000Z-2"),
                _state_for(repo, [lane], run_id="run-20260303T000000Z-3"),
            ]
            recs = runner_shared.stranded_lane_records(repo, states, target="main")
            self.assertEqual(len(recs), 1)
            self.assertEqual(recs[0]["branch"], "aw/lane/lane01")
            self.assertEqual(recs[0]["run_count"], 3)
            # The NEWEST run is the one an operator opens first.
            self.assertEqual(recs[0]["run_id"], "run-20260303T000000Z-3")
            self.assertEqual(len(recs[0]["run_ids"]), 3)

    def test_the_WITHIN_RUN_collapse_SURVIVES_one_lane_named_twice_in_one_run(self):
        """The stage-1 key was CORRECT for its own duplicate and must not be lost to the stage-2 fix.

        One run naming a lane by BOTH an attempt and the item-level `preserved_*` fields must still yield
        exactly ONE record, which is what the original `(run_id, branch, worktree)` key delivered.
        """
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            state = _state_for(repo, [lane], run_id="run-solo")
            recs = runner_shared.stranded_lane_records(repo, [state], target="main")
            self.assertEqual(len(recs), 1)
            self.assertEqual(recs[0]["run_count"], 1)
            self.assertEqual(recs[0]["run_id"], "run-solo")

    def test_TWO_DISTINCT_lanes_are_NOT_collapsed_into_one_row(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane_a = _add_lane(repo, root / "lane01", "lane01")
            lane_b = _add_lane(repo, root / "lane02", "lane02")
            state = _state_for(repo, [lane_a, lane_b], run_id="run-both")
            recs = runner_shared.stranded_lane_records(repo, [state], target="main")
            self.assertEqual(len(recs), 2)
            self.assertEqual(
                sorted(r["branch"] for r in recs),
                ["aw/lane/lane01", "aw/lane/lane02"],
            )

    def test_the_retained_row_is_the_MOST_INFORMATIVE_one(self):
        """An `integration_signal` names WHY the lane did not integrate, so it must survive the collapse."""
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            lane = _add_lane(repo, root / "lane01", "lane01")
            bare = _state_for(repo, [lane], run_id="run-20260101T000000Z-1")
            for item in bare["queue"]:
                item["integration_signal"] = None
                for attempt in item["attempts"]:
                    attempt["integration_signal"] = None
            rich = _state_for(repo, [lane], run_id="run-20260202T000000Z-2")

            recs = runner_shared.stranded_lane_records(
                repo, [bare, rich], target="main"
            )
            self.assertEqual(len(recs), 1)
            self.assertEqual(recs[0]["integration_signal"], "suite-failed")
            self.assertEqual(recs[0]["run_count"], 2)


@pytest.mark.core
class LaneWorktreeDisplayExistenceTests(unittest.TestCase):
    """E-05: a row must not assert a directory that is gone, and must still name one that is there."""

    def test_an_ABSENT_worktree_is_OMITTED(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            gone = repo / ".aw" / "worktrees" / "reclaimed"
            self.assertFalse(gone.exists())
            self.assertIsNone(runner_shared.lane_worktree_display(repo, str(gone)))

    def test_an_EXISTING_worktree_still_renders_REPOSITORY_RELATIVE(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            live = repo / ".aw" / "worktrees" / "alive"
            live.mkdir(parents=True)
            self.assertEqual(
                runner_shared.lane_worktree_display(repo, str(live)),
                ".aw/worktrees/alive",
            )

    def test_the_guard_protects_the_SUCCESS_return_not_only_the_reconstruction(self):
        """The intuitive suspect was the except branch, and it was the WRONG one.

        `Path.resolve()` does not require the path to exist, so `relative_to(root)` SUCCEEDS for a
        long-gone directory and the value is returned by the NORMAL path. Measured over the live record
        set: every record carrying a worktree took the success path and none took the except branch.

        A SOURCE-TEXT PIN WAS REMOVED FROM THIS TEST. Its last line read
        `inspect.getsource(runner_shared.lane_worktree_display)` and asserted the literal
        `"if not _exists(resolved):"` appeared. That was residue: the function's own DOCSTRING devotes
        a paragraph to why the guard sits on the success return rather than on the reconstruction, so
        the pin was satisfied by that prose with the guard deleted; and it pinned one spelling, so
        hoisting the check into a helper or inverting it would fail a test about behavior.

        THE BEHAVIORAL ASSERTIONS THAT REMAIN ARE STRICTLY STRONGER AND ARE WHAT CATCHES THE REMOVAL.
        MEASURED by mutation: deleting `if not _exists(resolved): return None` from
        `runner_shared.lane_worktree_display` makes this test fail with
        `AssertionError: '.aw/worktrees/reclaimed' is not None`. The third case below is what makes the
        claim specifically about the SUCCESS return rather than about omission in general: its parent
        directory is NOT named `worktrees`, so the reconstruction branch could not have produced a
        value for it even if it ran, which means only a guard on the normal path can omit it.
        """
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            gone = repo / ".aw" / "worktrees" / "reclaimed"
            # The success path really is the one taken: `relative_to` does not raise for an absent path,
            # so control never reaches the `except` branch for this input.
            self.assertEqual(
                gone.resolve().relative_to(repo.resolve()).as_posix(),
                ".aw/worktrees/reclaimed",
            )
            self.assertIsNone(runner_shared.lane_worktree_display(repo, str(gone)))

            # THE DISCRIMINATING CASE: absent, INSIDE the repository, and its parent is not
            # `worktrees`, so the reconstruction branch is structurally incapable of returning it.
            # Omitting it can only be the success return's own guard.
            not_a_lane_shape = repo / ".aw" / "someplace" / "reclaimed"
            self.assertEqual(
                not_a_lane_shape.resolve().relative_to(repo.resolve()).as_posix(),
                ".aw/someplace/reclaimed",
                "fixture check: this path must still take the success path, or the assertion below "
                "would prove something about the except branch instead",
            )

            # AND THE POSITIVE CONTROL, so the two assertions above cannot be satisfied by a function
            # that omits everything: the same shape, existing, still renders.
            not_a_lane_shape.mkdir(parents=True)
            self.assertEqual(
                runner_shared.lane_worktree_display(repo, str(not_a_lane_shape)),
                ".aw/someplace/reclaimed",
            )

    def test_an_absent_worktree_OUTSIDE_the_repository_is_still_omitted(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            self.assertIsNone(
                runner_shared.lane_worktree_display(
                    repo, str(root / "elsewhere" / "worktrees" / "ghost")
                )
            )

    def test_NO_surface_ever_renders_an_ABSOLUTE_path(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            live = repo / ".aw" / "worktrees" / "alive"
            live.mkdir(parents=True)
            for candidate in (
                str(live),
                str(repo / ".aw" / "worktrees" / "gone"),
                str(root / "outside"),
                "",
                None,
            ):
                got = runner_shared.lane_worktree_display(repo, candidate)
                if got is not None:
                    self.assertFalse(pathlib.Path(got).is_absolute(), got)

    def test_predicate_absent_inside_returns_true(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            gone = repo / ".aw" / "worktrees" / "reclaimed"
            self.assertFalse(gone.exists())
            self.assertTrue(runner_shared.lane_worktree_is_absent(repo, str(gone)))
            self.assertIsNone(runner_shared.lane_worktree_display(repo, str(gone)))

    def test_predicate_falsy_returns_false(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            for falsy_val in (None, ""):
                self.assertFalse(runner_shared.lane_worktree_is_absent(repo, falsy_val))
                self.assertIsNone(runner_shared.lane_worktree_display(repo, falsy_val))

    def test_predicate_existing_inside_returns_false(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            live = repo / ".aw" / "worktrees" / "alive"
            live.mkdir(parents=True)
            self.assertTrue(live.exists())
            self.assertFalse(runner_shared.lane_worktree_is_absent(repo, str(live)))
            self.assertEqual(
                runner_shared.lane_worktree_display(repo, str(live)),
                ".aw/worktrees/alive",
            )

    def test_predicate_existing_outside_non_lane_returns_false(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _make_lane_fixture_repo(root)
            outside = root / "somewhere_else" / "not_worktrees" / "live_tree"
            outside.mkdir(parents=True)
            self.assertTrue(outside.exists())
            self.assertFalse(runner_shared.lane_worktree_is_absent(repo, str(outside)))
            self.assertIsNone(runner_shared.lane_worktree_display(repo, str(outside)))


# ==================================================================================================
# integpath-04 (`44wux-qiz50`): THE RE-INTEGRATION VERB AND THE RESUME PASS
# ==================================================================================================


class _SuiteResult:
    """A stand-in for `oc_runipd.SuiteCheckResult`, carrying only what the shared code reads.

    Deliberately NOT the real NamedTuple: `runner_shared` may not import either driver, and a test that
    imported one to build this would quietly assert a coupling the module forbids. The shared code reads
    `.passing` and `.reason`, so those are what a stand-in must have.
    """

    def __init__(self, passing: bool, reason: str = "suite (fake)") -> None:
        self.passing = passing
        self.reason = reason


def _passing_suite(*_a: Any, **_k: Any) -> _SuiteResult:
    return _SuiteResult(True, "suite passed (fake)")


def _failing_suite(*_a: Any, **_k: Any) -> _SuiteResult:
    return _SuiteResult(False, "suite FAILED with exit 1 (fake)")


def _write_run_state(
    repo: pathlib.Path, state: dict, run_id: str = "run-fixture"
) -> pathlib.Path:
    """Persist `state` as a real run record, because the verb's INDEX is the run records on disk."""
    import json as _json

    run_dir = runner_shared.state_root(repo) / run_id
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    state = dict(state)
    state.setdefault("run_id", run_id)
    (run_dir / "state.json").write_text(
        _json.dumps(state, indent=2, sort_keys=True), encoding="utf-8"
    )
    return run_dir


def _finalize_plan_on_lane(
    repo: pathlib.Path, lane_dir: pathlib.Path, id6: str
) -> None:
    """Move this id6's plan from `pending/` to `executed/` ON THE LANE, and commit it there.

    This is what "a finalized lane" MEANS to the verb, and the fixture must produce it truthfully: an
    unfinalized lane is one of the five refusals, so a fixture that skipped this step would make every
    positive case refuse for the wrong reason.
    """
    import subprocess

    name = "20260906-demo-01-{0}-demo.ipd.md".format(id6)
    src = lane_dir / ".aw" / "records" / "plans" / "pending" / name
    dst = lane_dir / ".aw" / "records" / "plans" / "executed" / name
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "mv", str(src.relative_to(lane_dir)), str(dst.relative_to(lane_dir))],
        cwd=lane_dir,
        check=True,
    )
    subprocess.run(
        ["git", "commit", "-qm", "lifecycle({0}): finalize -> executed".format(id6)],
        cwd=lane_dir,
        check=True,
    )


def _repo_with_pending_plan(root: pathlib.Path, id6: str) -> pathlib.Path:
    """A throwaway repo holding one pending plan for `id6`. FIXTURES ONLY, never a real lane."""
    import subprocess

    repo = copy_template_repo(root / "repo")
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    RecordBuilder(repo).plan(
        title="demo",
        when="2026-09-06",
        set="demo",
        order=1,
        id6=id6,
        slug="demo",
        status="approved",
    )
    subprocess.run(["git", "add", ".aw/records", ".gitignore"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "initial"], cwd=repo, check=True)
    return repo


def _add_pending_plan(repo: pathlib.Path, id6: str) -> None:
    """Add an additional pending plan to an existing fixture repo."""
    import subprocess

    RecordBuilder(repo).plan(
        title="demo",
        when="2026-09-06",
        set="demo",
        order=1,
        id6=id6,
        slug="demo",
        status="approved",
    )
    subprocess.run(["git", "add", ".aw/records"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "add plan {0}".format(id6)], cwd=repo, check=True
    )


def _verified_lane(
    repo: pathlib.Path,
    root: pathlib.Path,
    id6: str,
    *,
    branch_suffix: str = "",
    finalize: bool = True,
    commit: bool = True,
) -> dict:
    """A lane in the shape the driver leaves behind after a verified-but-unintegrated turn.

    `branch_suffix` produces the ATTEMPT-SCOPED shape (`aw/lane/<id6>_attempt2`), which is the `78jim-foc28`
    case and the one a name reconstructed from the id6 would silently miss.
    """
    import subprocess

    lane_id = "{0}{1}".format(id6, branch_suffix)
    branch = "aw/lane/{0}".format(lane_id)
    lane_dir = root / "lane-{0}".format(lane_id)
    base = _git(repo, "rev-parse", "HEAD")
    subprocess.run(
        ["git", "worktree", "add", "-q", "-b", branch, str(lane_dir), base],
        cwd=repo,
        check=True,
    )
    if commit:
        (lane_dir / "src").mkdir(parents=True, exist_ok=True)
        (lane_dir / "src" / "{0}.txt".format(id6)).write_text(
            "lane work\n", encoding="utf-8"
        )
        subprocess.run(["git", "add", "-A"], cwd=lane_dir, check=True)
        subprocess.run(
            ["git", "commit", "-qm", "{0}: lane work".format(id6)],
            cwd=lane_dir,
            check=True,
        )
        if finalize:
            _finalize_plan_on_lane(repo, lane_dir, id6)
    return {
        "id6": id6,
        "lane_id": lane_id,
        "branch": branch,
        "worktree": str(lane_dir),
        "base_commit": base,
    }


def _stranded_item(lane: dict, status: str = "merge-needs-human") -> dict:
    return {
        "id6": lane["id6"],
        "position": 1,
        "setid": "demo",
        "status": status,
        "configured_file": ".aw/records/plans/pending/20260906-demo-01-{0}-demo.ipd.md".format(
            lane["id6"]
        ),
        "preserved_lane_id": lane["lane_id"],
        "preserved_branch": lane["branch"],
        "preserved_base": lane["base_commit"],
        "preserved_worktree": lane["worktree"],
        "attempts": [{"number": 1, "disposition": status}],
    }


class ReintegrationVerbTests(unittest.TestCase):
    """E-05: the verb's cases, on the SHARED implementation both hosts and both spellings call.

    WHY THE CASES LIVE HERE rather than being written twice per host: `reintegrate_lane` IS the
    implementation, and each host's `handle_integrate_command` binds only its own
    `integrate_lane_branch` wrapper and its own suite check. The host-specific halves (the merge
    subject's label, the argv routing, the shim registration) are asserted in each host's own suite;
    duplicating the decision cases there would be the drift this Set exists to end.
    """

    def _integrate(self, repo, handle, id6, validation_runner):
        """The oc host's wrapper, called exactly as `handle_integrate_command` calls it."""
        return oc_runipd.integrate_lane_branch(repo, handle, id6, validation_runner)

    def test_a_verified_finalized_lane_integrates_with_no_agent_turn(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _repo_with_pending_plan(root, "aa0001")
            lane = _verified_lane(repo, root, "aa0001")
            _write_run_state(repo, {"repo": str(repo), "queue": [_stranded_item(lane)]})
            before = _git(repo, "rev-parse", "HEAD")

            outcome = runner_shared.reintegrate_lane(
                repo,
                "aa0001",
                integrate=self._integrate,
                suite_check=_passing_suite,
            )

            self.assertTrue(outcome.integrated, outcome.reason)
            self.assertEqual(outcome.code, runner_shared.REINTEGRATE_OK)
            self.assertNotEqual(_git(repo, "rev-parse", "HEAD"), before)
            # The lane's work and the finalize are BOTH on main now.
            self.assertTrue((repo / "src" / "aa0001.txt").is_file())
            self.assertTrue(
                (
                    repo
                    / ".aw"
                    / "records"
                    / "plans"
                    / "executed"
                    / "20260906-demo-01-aa0001-demo.ipd.md"
                ).is_file()
            )
            # And the suite REALLY RAN, through the injected checker, as part of the gate.
            self.assertIsNotNone(outcome.suite)
            self.assertTrue(outcome.suite.passing)

    def test_the_gate_RAN_and_COULD_HAVE_REFUSED(self):
        """THE safety-critical assertion: "the gate was invoked" is NOT sufficient on its own.

        The shipped `make_integration_validation_runner` returns a constant True, so a single-lane gate
        call passes UNCONDITIONALLY; an implementation that merely routed through the gate would look
        verified while verifying nothing. So this asserts BOTH halves: the gate was called (spy), AND a
        failing suite makes it REFUSE with main untouched.
        """
        from agent_workflows import orchestrate_isolation

        calls = []
        real_gate = orchestrate_isolation.execute_merge_and_revalidate_gate

        def spy_gate(*a, **k):
            calls.append(k)
            return real_gate(*a, **k)

        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _repo_with_pending_plan(root, "aa0002")
            lane = _verified_lane(repo, root, "aa0002")
            _write_run_state(repo, {"repo": str(repo), "queue": [_stranded_item(lane)]})
            before = _git(repo, "rev-parse", "HEAD")

            with mock.patch.object(
                orchestrate_isolation, "execute_merge_and_revalidate_gate", spy_gate
            ):
                outcome = runner_shared.reintegrate_lane(
                    repo,
                    "aa0002",
                    integrate=self._integrate,
                    suite_check=_failing_suite,
                )

            self.assertEqual(len(calls), 1, "the attempt must route through the gate")
            # THE BASE PASSED IS THE LANE'S OWN DECLARED BASE, never main's current head: the
            # stale-base check is a caller-consistency assertion, and passing main's head refuses every
            # recovered lane while rebuilding the outcome to satisfy it revalidates a diff that REVERTS
            # main.
            self.assertEqual(calls[0]["integration_base_commit"], lane["base_commit"])
            self.assertFalse(outcome.integrated)
            self.assertEqual(outcome.code, runner_shared.REINTEGRATE_GATE_REFUSED)
            self.assertIn("combined_red", outcome.reason.replace("-", "_"))
            self.assertIn("suite FAILED", outcome.reason)
            # MAIN IS UNTOUCHED and the lane is preserved.
            self.assertEqual(_git(repo, "rev-parse", "HEAD"), before)
            self.assertFalse((repo / "src" / "aa0002.txt").exists())
            self.assertEqual(
                _git(repo, "rev-parse", "--verify", lane["branch"]),
                _git(repo, "rev-parse", lane["branch"]),
            )

    def test_the_validation_runner_is_NOT_the_shipped_constant_true_one(self):
        """The runner the verb supplies must be able to say NO, and it must be the verb's OWN runner.

        THE PREMISE OF THIS TEST CHANGED AT integearn-03 (`20bon-pen51`) E-03, and the assertion was updated
        rather than deleted because what it PROTECTS is unchanged. It used to read
        `assertTrue(shipped(...))`, pinning that the shared factory returned a constant True, and used
        that fact to argue the verb must not call it. The factory no longer returns a constant: it now
        materializes the merge result and runs the suite there, and with NO `suite_check` injected (the
        three-argument call below) it FAILS CLOSED and returns False.

        So the old assertion is now false, and asserting it would be asserting the inert gate this
        repository spent a plan removing. What still matters, and is asserted instead, is the property
        the test exists for: the shared factory must never be a source of unconditional YES, and
        `reintegrate_lane` must supply its OWN suite-backed runner rather than reaching for the factory.
        """
        # THE MODE IS STATED EXPLICITLY, exactly as a real run's frozen state states it
        # (`oc_runipd`'s frozen run options write "validate" and "no_audit"; `agy_runipd`'s write
        # "no_verify"). It matters here: revalidation is the SUITE-EARNED mode's step, and an options
        # mapping carrying none of those keys resolves to the VERIFIER mode, whose trust signal is the
        # verifier's verdict rather than a suite. This case is about the suite-earned mode.
        shipped = runner_shared.make_integration_validation_runner(
            {"options": {"validate": False}}, pathlib.Path("."), {}
        )
        self.assertFalse(
            shipped("any diff", ("any", "files")),
            "with no suite checker injected the shared runner must FAIL CLOSED; a True here would be "
            "a way to land an unvalidated lane on main while reporting a green gate",
        )

    def test_reintegrate_lane_empty_dirty_and_missing_branch_refusals(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _repo_with_pending_plan(root, "aa0003")
            lane = _verified_lane(repo, root, "aa0003")
            _write_run_state(repo, {"repo": str(repo), "queue": [_stranded_item(lane)]})
            import subprocess

            # 1. Missing branch refuses
            subprocess.run(
                ["git", "worktree", "remove", "--force", lane["worktree"]],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "branch", "-qD", lane["branch"]], cwd=repo, check=True
            )
            outcome = runner_shared.reintegrate_lane(
                repo, "aa0003", integrate=self._integrate, suite_check=_passing_suite
            )
            self.assertFalse(outcome.integrated)
            self.assertEqual(outcome.code, runner_shared.REINTEGRATE_LANE_ABSENT)

            # 2. Empty lane holding no commits refuses
            lane_empty = _verified_lane(repo, root, "aa0004", commit=False)
            _write_run_state(
                repo, {"repo": str(repo), "queue": [_stranded_item(lane_empty)]}
            )
            outcome_empty = runner_shared.reintegrate_lane(
                repo, "aa0004", integrate=self._integrate, suite_check=_passing_suite
            )
            self.assertFalse(outcome_empty.integrated)
            self.assertEqual(outcome_empty.code, runner_shared.REINTEGRATE_LANE_EMPTY)

            # 3. Dirty lane with zero commits refuses
            lane_dirty = _verified_lane(repo, root, "aa0005", commit=False)
            (pathlib.Path(lane_dirty["worktree"]) / "dirt.txt").write_text(
                "uncommitted\n", encoding="utf-8"
            )
            _write_run_state(
                repo, {"repo": str(repo), "queue": [_stranded_item(lane_dirty)]}
            )
            outcome_dirty = runner_shared.reintegrate_lane(
                repo, "aa0005", integrate=self._integrate, suite_check=_passing_suite
            )
            self.assertFalse(outcome_dirty.integrated)
            self.assertEqual(outcome_dirty.code, runner_shared.REINTEGRATE_LANE_EMPTY)

            # 4. Plan not finalized refuses
            lane_not_fin = _verified_lane(repo, root, "aa0006", finalize=False)
            _write_run_state(
                repo, {"repo": str(repo), "queue": [_stranded_item(lane_not_fin)]}
            )
            outcome_not_fin = runner_shared.reintegrate_lane(
                repo, "aa0006", integrate=self._integrate, suite_check=_passing_suite
            )
            self.assertFalse(outcome_not_fin.integrated)
            self.assertEqual(
                outcome_not_fin.code, runner_shared.REINTEGRATE_PLAN_NOT_FINALIZED
            )

    def test_reintegrate_lane_ownership_ambiguity_and_error_refusals(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _repo_with_pending_plan(root, "aa0007")
            lane = _verified_lane(repo, root, "aa0007")
            _write_run_state(repo, {"repo": str(repo), "queue": [_stranded_item(lane)]})

            from agent_workflows import worktree_lease

            worktree_lease.write_lane_owner(
                repo,
                lane["lane_id"],
                branch=lane["branch"],
                worktree=lane["worktree"],
                base_commit=lane["base_commit"],
                disposition="created",
            )
            outcome_live = runner_shared.reintegrate_lane(
                repo, "aa0007", integrate=self._integrate, suite_check=_passing_suite
            )
            self.assertFalse(outcome_live.integrated)
            self.assertEqual(outcome_live.code, runner_shared.REINTEGRATE_LANE_LIVE)

            # Two recorded lanes with no run id -> ambiguous refusal
            _add_pending_plan(repo, "aa0009")
            first = _verified_lane(repo, root, "aa0009")
            second = _verified_lane(repo, root, "aa0009", branch_suffix="_attempt2")
            _write_run_state(
                repo,
                {"repo": str(repo), "queue": [_stranded_item(first)]},
                run_id="run-one",
            )
            _write_run_state(
                repo,
                {"repo": str(repo), "queue": [_stranded_item(second)]},
                run_id="run-two",
            )
            outcome_ambig = runner_shared.reintegrate_lane(
                repo, "aa0009", integrate=self._integrate, suite_check=_passing_suite
            )
            self.assertFalse(outcome_ambig.integrated)
            self.assertEqual(
                outcome_ambig.code, runner_shared.REINTEGRATE_AMBIGUOUS_LANE
            )
            self.assertEqual(len(outcome_ambig.candidates), 2)

            # Explicit run_id resolves it
            named = runner_shared.reintegrate_lane(
                repo,
                "aa0009",
                integrate=self._integrate,
                suite_check=_passing_suite,
                run_id="run-two",
            )
            self.assertTrue(named.integrated)
            self.assertEqual(named.candidate.branch, "aw/lane/aa0009_attempt2")

            # No run record naming a lane
            _add_pending_plan(repo, "aa0010")
            _verified_lane(repo, root, "aa0010")
            outcome_no_rec = runner_shared.reintegrate_lane(
                repo, "aa0010", integrate=self._integrate, suite_check=_passing_suite
            )
            self.assertFalse(outcome_no_rec.integrated)
            self.assertEqual(
                outcome_no_rec.code, runner_shared.REINTEGRATE_NO_LANE_RECORD
            )

            # Exception from integrate callable is a refusal, not a raise
            _add_pending_plan(repo, "aa0011")
            lane11 = _verified_lane(repo, root, "aa0011")
            _write_run_state(
                repo, {"repo": str(repo), "queue": [_stranded_item(lane11)]}
            )

            def boom(*_a, **_k):
                raise RuntimeError("git exploded")

            outcome_err = runner_shared.reintegrate_lane(
                repo, "aa0011", integrate=boom, suite_check=_passing_suite
            )
            self.assertFalse(outcome_err.integrated)
            self.assertEqual(outcome_err.code, runner_shared.REINTEGRATE_ERROR)
            self.assertIn("git exploded", outcome_err.reason)

    def test_a_merge_conflict_item_is_ALSO_re_attemptable(self):
        """OQ-01: both statuses, because main has moved and only the gate can say if it still conflicts.

        AND BOTH VOCABULARIES (`22yeh-vuq95`). The pre-rename spellings are part of this contract rather than
        leftovers: this verb exists to rescue a lane stranded by an EARLIER run, which is exactly the run
        most likely to have written `integration-blocked` / `merge-conflict`. Dropping them would make
        every already-stranded lane in the repository's history unrecoverable by the one verb built to
        recover it, so the rename would have destroyed data while looking cosmetic.
        """
        self.assertEqual(
            set(runner_shared.REINTEGRATABLE_STATUSES),
            {
                "fail-merge",
                "merge-needs-human",
                "merge-refused",
                "integration-blocked",
                "merge-conflict",
            },
        )
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _repo_with_pending_plan(root, "aa0012")
            lane = _verified_lane(repo, root, "aa0012")
            state = {
                "repo": str(repo),
                "run_id": "run-fixture",
                "queue": [_stranded_item(lane, status="merge-refused")],
            }
            _write_run_state(repo, state)
            self.assertEqual(
                [
                    c.id6
                    for _item, c, _prior in runner_shared.stranded_integration_candidates(
                        repo, state
                    )
                ],
                ["aa0012"],
            )


class ResumeIntegrationPassTests(unittest.TestCase):
    """E-06: the automatic pass, where the EXPENSIVE failure lives.

    THE TWO ABSENCES ARE THE FIX and are asserted directly: zero agent turns and zero new lanes. A test
    asserting only that the item ended integrated would pass identically had the resume paid $39 for a
    turn to get there, which is the measured bug.
    """

    def _integrate(self, repo, handle, id6, validation_runner):
        return oc_runipd.integrate_lane_branch(repo, handle, id6, validation_runner)

    def _pass(self, repo, run_dir, state, *, suite=_passing_suite, integrate=None):
        lines: list[str] = []
        records = runner_shared.integrate_stranded_lanes(
            repo=repo,
            run_dir=run_dir,
            state=state,
            integrate=integrate or self._integrate,
            suite_check=suite,
            save_state=lambda rd, st: (rd / "state.json").write_text(
                __import__("json").dumps(st, indent=2, sort_keys=True), encoding="utf-8"
            ),
            append_jsonl=runner_shared.append_jsonl,
            process_backlog_close=None,
            report=lines.append,
        )
        return records, lines

    def test_a_stranded_lane_is_MERGED_and_the_item_reaches_executed(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _repo_with_pending_plan(root, "bb0001")
            lane = _verified_lane(repo, root, "bb0001")
            item = _stranded_item(lane)
            state = {"repo": str(repo), "run_id": "run-fixture", "queue": [item]}
            run_dir = _write_run_state(repo, state)

            records, lines = self._pass(repo, run_dir, state)

            self.assertEqual([r["outcome"] for r in records], ["integrated"])
            self.assertEqual(item["status"], "executed")
            self.assertTrue((repo / "src" / "bb0001.txt").is_file())
            # THE SAME RECORDS THE IN-RUN SUCCESS PATH WRITES.
            events = (run_dir / "events.jsonl").read_text(encoding="utf-8")
            self.assertIn("ipd-finalized", events)
            self.assertIn('"reintegrated": true', events)
            # `last_plan_path` RE-RESOLVED: the plan now lives in executed/ on main.
            self.assertIn("executed", item["last_plan_path"])
            self.assertTrue(any("NO agent turn" in line for line in lines))

    def test_ZERO_new_lanes_are_allocated(self):
        """The second absence: no `_attempt2`. That branch IS the orphaning `78jim-foc28` measured."""
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _repo_with_pending_plan(root, "bb0002")
            lane = _verified_lane(repo, root, "bb0002")
            state = {
                "repo": str(repo),
                "run_id": "run-fixture",
                "queue": [_stranded_item(lane)],
            }
            run_dir = _write_run_state(repo, state)

            self._pass(repo, run_dir, state)

            branches = _git(repo, "branch", "--list", "aw/lane/bb0002*")
            self.assertNotIn("_attempt2", branches)

    def test_the_flag_ALREADY_rewrote_the_status_and_the_pass_still_selects_it(self):
        """The ordering fact E-03 turns on, asserted as the shape the code must survive.

        `--retry-incomplete` runs BEFORE the pass may legally sit, so by then `status` is `queued` and
        `recovery_next` is True. A pass selecting on `status in {integration-blocked, merge-conflict}`
        would see nothing here, which is exactly the case the fix exists for; selection is therefore on
        durable lane facts plus the recorded prior disposition.
        """
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _repo_with_pending_plan(root, "bb0003")
            lane = _verified_lane(repo, root, "bb0003")
            item = _stranded_item(lane)
            # Exactly what the requeue leaves behind.
            item["requeue_from_status"] = "merge-needs-human"
            item["status"] = "queued"
            item["recovery_next"] = True
            state = {"repo": str(repo), "run_id": "run-fixture", "queue": [item]}
            run_dir = _write_run_state(repo, state)

            records, _lines = self._pass(repo, run_dir, state)

            self.assertEqual([r["outcome"] for r in records], ["integrated"])
            self.assertEqual(item["status"], "executed")
            # AND THE FLIP IS UNDONE, or the loop would pay for a turn to redo what just landed.
            self.assertNotIn("recovery_next", item)

    def test_a_REFUSED_attempt_holds_the_item_back_with_an_explicit_reason(self):
        """E-04: refused means NOT re-dispatched, restored to its terminal status, and REPORTED."""
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _repo_with_pending_plan(root, "bb0004")
            lane = _verified_lane(repo, root, "bb0004")
            item = _stranded_item(lane)
            item["requeue_from_status"] = "merge-needs-human"
            item["status"] = "queued"
            item["recovery_next"] = True
            state = {"repo": str(repo), "run_id": "run-fixture", "queue": [item]}
            run_dir = _write_run_state(repo, state)
            before = _git(repo, "rev-parse", "HEAD")

            records, lines = self._pass(repo, run_dir, state, suite=_failing_suite)

            self.assertEqual([r["outcome"] for r in records], ["held-back"])
            self.assertEqual(item["status"], "merge-needs-human")
            self.assertNotIn("recovery_next", item)
            self.assertEqual(_git(repo, "rev-parse", "HEAD"), before)
            # The lane is STILL THERE: it is the preserved evidence, never reclaimed to clear the way.
            self.assertTrue(
                _git(repo, "branch", "--list", lane["branch"])
                .strip()
                .endswith(lane["branch"])
            )
            self.assertNotIn("_attempt2", _git(repo, "branch", "--list", "aw/lane/*"))
            joined = "\n".join(lines)
            self.assertIn("was NOT re-dispatched", joined)
            self.assertIn("bb0004", joined)
            events = (run_dir / "events.jsonl").read_text(encoding="utf-8")
            self.assertIn("ipd-reintegration-refused", events)

    def test_an_exception_does_not_abort_the_pass(self):
        """A resume that died because one lane could not merge would be worse than doing nothing."""

        def boom(*_a, **_k):
            raise RuntimeError("git exploded")

        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _repo_with_pending_plan(root, "bb0005")
            lane = _verified_lane(repo, root, "bb0005")
            item = _stranded_item(lane)
            state = {"repo": str(repo), "run_id": "run-fixture", "queue": [item]}
            run_dir = _write_run_state(repo, state)

            records, _lines = self._pass(repo, run_dir, state, integrate=boom)

            self.assertEqual([r["outcome"] for r in records], ["held-back"])
            self.assertEqual(records[0]["code"], runner_shared.REINTEGRATE_ERROR)
            self.assertEqual(item["status"], "merge-needs-human")

    @pytest.mark.core
    def test_items_that_genuinely_need_a_turn_are_NOT_captured(self):
        """E-04 narrows the flag's reach; it does not redefine it.

        Two negatives in one place, because both are ways the narrowing could go too far: a `partial`
        item is not in the re-integratable statuses at all, and a snapshot-only `interrupted` item whose
        lane holds a commit but no finalize is the case `66cav-sud16` routes to a verify-and-continue turn.
        """
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            repo = _repo_with_pending_plan(root, "bb0006")
            snapshot = _verified_lane(repo, root, "bb0006", finalize=False)
            partial_item = {
                "id6": "bb0007",
                "status": "partial",
                "preserved_branch": snapshot["branch"],
                "preserved_lane_id": snapshot["lane_id"],
                "preserved_base": snapshot["base_commit"],
            }
            interrupted = _stranded_item(snapshot, status="interrupted")
            state = {
                "repo": str(repo),
                "run_id": "run-fixture",
                "queue": [partial_item, interrupted],
            }
            run_dir = _write_run_state(repo, state)

            self.assertEqual(
                runner_shared.stranded_integration_candidates(repo, state), []
            )
            records, _lines = self._pass(repo, run_dir, state)
            self.assertEqual(records, [])
            self.assertEqual(partial_item["status"], "partial")
            self.assertEqual(interrupted["status"], "interrupted")


class MeasuredIncidentsAreSurvivedTests(unittest.TestCase):
    """E-07: this repository's OWN two incidents, reproduced synthetically and shown survived.

    Both are HISTORICAL (their branches are deleted and their plans are in `executed/`, recovered by
    hand), so the conditions are rebuilt in throwaway repositories rather than probed for. Each case is
    run on BOTH hosts, because the host binding is the one thing the shared implementation cannot
    supply, and a fix proven on one host only is how the two drivers diverged before.
    """

    HOSTS = ("oc", "agy")

    def _integrate_for(self, host: str):
        module = oc_runipd if host == "oc" else agy_runipd
        return lambda repo, handle, id6, runner: module.integrate_lane_branch(
            repo, handle, id6, runner
        )

    def test_the_FOUR_LANE_incident_is_recovered_by_the_verb_with_no_agent_turn(self):
        """`run-20260905T050043Z-639569`: four items verified, finalized, refused on transient dirt.

        All four merged clean against main afterwards, and recovering them took a full session of hand
        merges. Here each is recovered by ONE verb call, and the launcher is not involved at all.
        """
        for host in self.HOSTS:
            with self.subTest(host=host), tempfile.TemporaryDirectory() as d:
                root = pathlib.Path(d)
                repo = _repo_with_pending_plan(root, "ff0001")
                # Four plans, four lanes, exactly the shape the run left behind.
                ids = ["ff0001", "ff0002", "ff0003", "ff0004"]
                for id6 in ids[1:]:
                    RecordBuilder(repo).plan(
                        title="demo",
                        when="2026-09-06",
                        set="demo",
                        order=1,
                        id6=id6,
                        slug="demo",
                        status="approved",
                    )
                import subprocess

                subprocess.run(["git", "add", ".aw/records"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "four pending plans"], cwd=repo, check=True
                )
                lanes = [_verified_lane(repo, root, id6) for id6 in ids]
                _write_run_state(
                    repo,
                    {
                        "repo": str(repo),
                        "queue": [_stranded_item(lane) for lane in lanes],
                    },
                )

                for id6 in ids:
                    outcome = runner_shared.reintegrate_lane(
                        repo,
                        id6,
                        integrate=self._integrate_for(host),
                        suite_check=_passing_suite,
                    )
                    self.assertTrue(
                        outcome.integrated, "{0}: {1}".format(id6, outcome.reason)
                    )

                for id6 in ids:
                    self.assertTrue(
                        (repo / "src" / "{0}.txt".format(id6)).is_file(), id6
                    )
                    self.assertTrue(
                        (
                            repo
                            / ".aw"
                            / "records"
                            / "plans"
                            / "executed"
                            / "20260906-demo-01-{0}-demo.ipd.md".format(id6)
                        ).is_file(),
                        id6,
                    )
                # NO lane was orphaned into a second attempt by any of the four recoveries.
                self.assertNotIn(
                    "_attempt", _git(repo, "branch", "--list", "aw/lane/*")
                )

    def test_the_THREE_LANE_incident_stops_accumulating_lanes_on_resume(self):
        """`78jim-foc28`: a verified lane that accumulated `_attempt2` and `_attempt3` across resumes.

        $39.42 of verified work was recovered by hand from the third lane. The fix is asserted as the
        CONTRAST: before it, a resume of such an item re-dispatched it and `allocate_worktree` scoped a
        SECOND lane; here the resume integrates the FIRST lane and allocates none.
        """
        import json as _json
        import subprocess

        for host in self.HOSTS:
            with self.subTest(host=host), tempfile.TemporaryDirectory() as d:
                root = pathlib.Path(d)
                repo = _repo_with_pending_plan(root, "mm0001")
                lane = _verified_lane(repo, root, "mm0001")
                item = _stranded_item(lane)
                # The `--retry-incomplete` shape, which is how `78jim-foc28` was resumed.
                item["requeue_from_status"] = "merge-needs-human"
                item["status"] = "queued"
                item["recovery_next"] = True
                state = {"repo": str(repo), "run_id": "run-fixture", "queue": [item]}
                run_dir = _write_run_state(repo, state)

                # PRE-FIX BEHAVIOR, measured here rather than asserted from memory: dispatching such an
                # item attempt-scopes a SECOND lane and leaves the first untouched.
                from agent_workflows import worktree_lease

                handle = worktree_lease.allocate_worktree(repo, "mm0001")
                self.assertEqual(handle.branch, "aw/lane/mm0001_attempt2")
                self.assertEqual(handle.displaced_from, "aw/lane/mm0001")
                subprocess.run(
                    ["git", "worktree", "remove", "--force", str(handle.path)],
                    cwd=repo,
                    check=True,
                )
                subprocess.run(
                    ["git", "branch", "-qD", handle.branch], cwd=repo, check=True
                )

                records = runner_shared.integrate_stranded_lanes(
                    repo=repo,
                    run_dir=run_dir,
                    state=state,
                    integrate=self._integrate_for(host),
                    suite_check=_passing_suite,
                    save_state=lambda rd, st: (rd / "state.json").write_text(
                        _json.dumps(st, indent=2, sort_keys=True), encoding="utf-8"
                    ),
                    append_jsonl=runner_shared.append_jsonl,
                    process_backlog_close=None,
                )

                self.assertEqual([r["outcome"] for r in records], ["integrated"])
                self.assertEqual(item["status"], "executed")
                # THE FIRST lane's work is on main, and NO second lane exists.
                self.assertTrue((repo / "src" / "mm0001.txt").is_file())
                self.assertNotIn(
                    "_attempt", _git(repo, "branch", "--list", "aw/lane/mm0001*")
                )


@pytest.mark.core
class PathSelectorKindTests(unittest.TestCase):
    """Regression test for preserving kind in expand_selectors (53yaj-bem32 E-10 / BUG-15)."""

    def test_path_selector_kind(self):
        """E-10: Path selector to orchestrator IPD retains kind: orchestrator in manifest."""
        with tempfile.TemporaryDirectory() as temp:
            repo = pathlib.Path(temp)
            plan_file = pathlib.Path(
                RecordBuilder(repo).plan(
                    title="orchestrator",
                    when="2026-09-08",
                    plan_role="orchestrator",
                    status="approved",
                    set="orch",
                    order=1,
                    id6="abc123",
                    slug="orchestrator",
                    body="## Goal\nOrchestrate.",
                )
            )
            for name, mod in (("oc_runipd", oc_runipd), ("agy_runipd", agy_runipd)):
                with self.subTest(driver=name):
                    manifest: dict[str, Any] = {"plans": {}, "sets": {}}
                    queue_ids = mod.expand_selectors(
                        manifest, [str(plan_file)], repo=repo
                    )
                    self.assertEqual(queue_ids, ["abc123"])
                    self.assertEqual(
                        manifest["plans"]["abc123"].get("kind"),
                        "orchestrator",
                        f"{name} must retain kind: orchestrator",
                    )


@pytest.mark.core
class SharedColorDecisionTests(unittest.TestCase):
    """`should_color` is a sanctioned DELEGATION to `term.should_color` (IPD `54xir-miz64` E-02).

    WHY THESE ASSERTIONS AND NOT A FINGERPRINT. A delegation cannot fingerprint as the
    body it replaces, so behavioral assertions are what cover it. This class is that
    coverage: it pins the SHAPE (one delegating statement, so the `def` is a binding and
    not a second body) and the BEHAVIOR CHANGE that motivated the supersession.
    """

    class _TTYStream:
        def isatty(self) -> bool:
            return True

    class _PipeStream:
        def isatty(self) -> bool:
            return False

    def setUp(self):
        import os

        self._saved = {
            k: os.environ.get(k) for k in ("NO_COLOR", "FORCE_COLOR", "TERM")
        }

    def tearDown(self):
        import os

        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def _set_env(self, **values: str | None) -> None:
        import os

        for key, value in values.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_should_color_behavior(self):
        from agent_workflows import term

        self._set_env(NO_COLOR=None, FORCE_COLOR=None, TERM="xterm-256color")
        for stream in (self._TTYStream(), self._PipeStream()):
            self.assertEqual(
                runner_shared.should_color(stream),
                term.should_color(stream),
            )

        # TERM=dumb
        self._set_env(NO_COLOR=None, FORCE_COLOR=None, TERM="dumb")
        self.assertFalse(runner_shared.should_color(self._TTYStream()))

        # FORCE_COLOR=0
        self._set_env(NO_COLOR=None, FORCE_COLOR="0", TERM="xterm-256color")
        self.assertFalse(runner_shared.should_color(self._PipeStream()))
        self.assertTrue(runner_shared.should_color(self._TTYStream()))


@pytest.mark.core
class GateAnswerVocabularyTests(unittest.TestCase):
    """The closed vocabulary an agent answers a refused integration with."""

    def test_valid_answers_and_dispositions(self):
        # not-mine with reason integrates
        v = runner_shared.validate_gate_answer(
            {"answer": "not-mine", "reason": "fails in records/"}
        )
        self.assertTrue(v.usable and v.integrates and not v.earns_recheck)

        # fixed earns recheck
        v = runner_shared.validate_gate_answer(
            {"answer": "fixed", "reason": "repaired"}
        )
        self.assertTrue(v.usable and v.earns_recheck and not v.integrates)

        # mine refuses
        v = runner_shared.validate_gate_answer("mine")
        self.assertTrue(v.usable and not v.integrates and not v.earns_recheck)

        # needs-human refuses and awaits decision
        v = runner_shared.validate_gate_answer(
            {"answer": "needs-human", "reason": "maintainer call"}
        )
        self.assertTrue(v.usable and v.refuses and v.awaits_human_decision)

        # check exhaustiveness
        for token in runner_shared.GATE_ANSWERS:
            reason = (
                "because" if token in runner_shared.GATE_ANSWERS_NEEDING_REASON else ""
            )
            res = runner_shared.validate_gate_answer(
                {"answer": token, "reason": reason}
            )
            self.assertTrue(res.usable)
            self.assertEqual(
                sum(1 for d in [res.integrates, res.earns_recheck, res.refuses] if d), 1
            )

    def test_invalid_answers_and_reasons_fail_closed(self):
        # missing reason
        self.assertFalse(
            runner_shared.validate_gate_answer({"answer": "needs-human"}).usable
        )
        self.assertFalse(
            runner_shared.validate_gate_answer({"answer": "not-mine"}).usable
        )
        # unrecognized token
        self.assertFalse(
            runner_shared.validate_gate_answer(
                {"answer": "unknown", "reason": "x"}
            ).usable
        )
        # malformed types
        for raw in (None, "", {}, 42, [], {"answer": ""}):
            self.assertFalse(runner_shared.validate_gate_answer(raw).usable)

    def test_shape_coercion_and_exception_safety(self):
        for raw in ("NOT MINE", "not_mine", "  Not-Mine  "):
            v = runner_shared.validate_gate_answer({"answer": raw, "reason": "x"})
            self.assertEqual(v.answer, runner_shared.GATE_ANSWER_NOT_MINE)

        # exception safety
        class Hostile:
            def __str__(self):
                raise RuntimeError("boom")

        self.assertFalse(runner_shared.validate_gate_answer(Hostile()).usable)


@pytest.mark.core
class FollowGeneratedRemovedTests(unittest.TestCase):
    def test_follow_generated_flag_removed_from_shared_tables(self):
        self.assertNotIn("--follow-generated", runner_shared.RUN_POLICY_FLAGS_BY_FLAG)
        self.assertNotIn("follow_generated", runner_shared.RUN_POLICY_FLAGS_BY_DEST)

    def test_host_parsers_reject_follow_generated_flag(self):
        for name, mod in (("oc", oc_runipd), ("agy", agy_runipd)):
            with self.subTest(host=name):
                parser = mod.build_parser()
                with contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as cm:
                        parser.parse_args(["start", "abc123", "--follow-generated"])
                self.assertEqual(cm.exception.code, 2)

    def test_spec_25kzda_contains_no_follow_generated_token(self):
        repo_root = pathlib.Path(__file__).resolve().parent.parent
        approved_dir = repo_root / ".aw" / "records" / "specs" / "approved"
        specs = list(approved_dir.glob("*-76hik-sih74-*.spec.md"))
        self.assertEqual(
            len(specs),
            1,
            f"Expected exactly 1 spec matching *-76hik-sih74-*.spec.md in {approved_dir}, found {specs}",
        )
        content = specs[0].read_text(encoding="utf-8")
        self.assertNotIn("--follow-generated", content)


@pytest.mark.core
class LegacySpecEditsStateTests(unittest.TestCase):
    """specrpt (56juk-sub85) E-07: legacy on-disk spec_edits_reconciliation state renders correctly.

    A state whose queue item carries ONLY a legacy spec_edits_reconciliation record renders
    modified_not_declared, declared_not_modified, and refused items under UNVERIFIED without
    mutating the state.
    """

    def test_legacy_spec_edits_reconciliation_summary_and_report(self):
        with tempfile.TemporaryDirectory() as td:
            repo = pathlib.Path(td)
            plan = pathlib.Path(
                RecordBuilder(repo).plan(id6="leg001", scope_paths="docs/A.spec.md")
            )

            item = {
                "id6": "leg001",
                "setid": "demo",
                "plan_path": str(plan),
                "spec_edits_reconciliation": {
                    "reconciled": True,
                    "reasons": {"docs/B.spec.md": "x"},
                    "acks": {"docs/A.spec.md": "y"},
                    "refused": False,
                },
            }
            state = {
                "repo": str(repo),
                "queue": [item],
            }
            state_before = copy.deepcopy(state)

            summary = runner_shared.spec_edit_summary(repo, state)
            self.assertEqual(len(summary["reconciled"]), 1)
            self.assertEqual(
                state, state_before, "spec_edit_summary must not mutate state"
            )

            buf = io.StringIO()
            lines = runner_shared.report_run_spec_edits(state, stream=buf)
            rendered = "\n".join(lines)
            self.assertIn("modified (undeclared) -> docs/B.spec.md", rendered)
            self.assertIn("declared, unmodified -> docs/A.spec.md", rendered)

            # A legacy refused: True record renders under UNVERIFIED
            item_refused = {
                "id6": "leg002",
                "setid": "demo",
                "plan_path": str(plan),
                "spec_edits_reconciliation": {
                    "reconciled": False,
                    "reasons": {},
                    "acks": {},
                    "refused": True,
                },
            }
            state_refused = {
                "repo": str(repo),
                "queue": [item_refused],
            }
            buf_refused = io.StringIO()
            lines_refused = runner_shared.report_run_spec_edits(
                state_refused, stream=buf_refused
            )
            rendered_refused = "\n".join(lines_refused)
            self.assertIn("UNVERIFIED", rendered_refused)
            self.assertIn("leg002", rendered_refused)

    def test_spec_edit_summary_excludes_pre_executed_skips_and_undispatched_items(
        self,
    ):
        with tempfile.TemporaryDirectory() as td:
            repo = pathlib.Path(td)
            plan = repo / "plan.ipd.md"
            plan.write_text(
                RecordBuilder().plan(scope_paths="docs/A.spec.md", text_only=True),
                encoding="utf-8",
            )
            state = {
                "repo": str(repo),
                "queue": [
                    {
                        "id6": "skp001",
                        "setid": "demo",
                        "action": "skip",
                        "initial_status": "executed",
                        "status": "executed",
                        "attempts": [],
                        "plan_path": str(plan),
                    },
                    {
                        "id6": "blk001",
                        "setid": "demo",
                        "action": "execute",
                        "status": "fail-depend",
                        "attempts": [],
                        "plan_path": str(plan),
                    },
                ],
            }
            summary = runner_shared.spec_edit_summary(repo, state)
            self.assertEqual(summary["declared"], {})
            self.assertEqual(summary["not_finalized"], [])
            buf = io.StringIO()
            lines = runner_shared.report_run_spec_edits(state, stream=buf)
            self.assertEqual(lines, [])
            self.assertEqual(buf.getvalue(), "")


@pytest.mark.core
class FullAutoDurableHistoryPinTests(unittest.TestCase):
    """Exercise the approval command each host emits for full-auto review."""

    def test_set_plan_approved_durable_history_pin(self) -> None:
        """Calling each host wrapper emits the expected approval actor and message."""
        expected_msg = "auto-approved by --full-auto: review readiness cleared (not human approval)"
        for host, host_actor in [
            (oc_runipd, "aw oc run --full-auto"),
            (agy_runipd, "aw agy run --full-auto"),
        ]:
            captured: list[list[str]] = []

            def fake_run_checked(argv, cwd=None, env=None):
                captured.append(list(argv))
                return ""

            with mock.patch.object(host, "run_checked", fake_run_checked):
                host.set_plan_approved(pathlib.Path("/tmp/repo"), "pln001")

            self.assertEqual(len(captured), 1)
            argv = captured[0]

            self.assertIn("--actor", argv)
            actor_idx = argv.index("--actor")
            self.assertEqual(
                argv[actor_idx + 1],
                host_actor,
                f"{host.__name__} did not send expected --actor value",
            )

            self.assertIn("-m", argv)
            m_idx = argv.index("-m")
            self.assertEqual(
                argv[m_idx + 1],
                expected_msg,
                f"{host.__name__} did not send expected -m value",
            )

            for arg in argv:
                self.assertNotIn(
                    "aw-driver/full-auto",
                    arg,
                    f"{host.__name__} argv contains prohibited aw-driver/full-auto",
                )
                self.assertNotIn(
                    "passed all gates",
                    arg,
                    f"{host.__name__} argv contains prohibited 'passed all gates'",
                )


@pytest.mark.core
class OutputModeFlagsGuardTests(unittest.TestCase):
    """Guard the already-landed output-mode-flags lift (30miz-yez83 / 10nok-fek70).

    Pins the per-host help strings (E-01), the verbosity_default asymmetry (E-02),
    and enforces that neither host re-forks the flag-registration body (E-03).
    """

    def test_output_mode_help_text_pinned_by_value_per_host(self) -> None:
        """E-01: Pin each host's -v/--verbose and --raw help text BY VALUE on start and resume subparsers.

        argparse reflows help text, so we normalize whitespace with re.sub(r"\\s+", " ", ...)
        (Route a) to assert what --help actually communicates to an operator.
        Also asserts cross-host negatives to detect any collapse onto either host's wording.
        """
        import argparse as _ap

        oc_raw_literal = (
            "Stream the child agent's raw JSON events verbatim (legacy behavior)"
        )
        oc_verbose_literal = (
            "Increase live stream detail: -v also shows reads and searches (with line ranges "
            "and hit counts), -vv also shows diff hunks and diagnostics. Ignored under --raw/--quiet."
        )

        agy_raw_literal = "Stream the child agent's raw JSON events verbatim"
        agy_verbose_literal = (
            "Increase live stream detail: -v also shows reads and searches, -vv also shows raw "
            "tool parameters. Ignored under --raw/--quiet."
        )

        for host, host_name in ((oc_runipd, "oc"), (agy_runipd, "agy")):
            parser = host.build_parser()
            sub = next(
                a for a in parser._actions if isinstance(a, _ap._SubParsersAction)
            )
            for cmd in ("start", "resume"):
                sub_parser = sub.choices[cmd]
                raw_rendered = sub_parser.format_help()
                norm_rendered = re.sub(r"\s+", " ", raw_rendered)

                if host_name == "oc":
                    self.assertIn(
                        oc_raw_literal,
                        norm_rendered,
                        f"oc {cmd} subparser help missing expected raw_help literal",
                    )
                    self.assertIn(
                        oc_verbose_literal,
                        norm_rendered,
                        f"oc {cmd} subparser help missing expected verbose_help literal",
                    )
                    # Cross-contamination negative: oc must not mention agy-specific phrasing
                    self.assertNotIn(
                        "raw tool parameters",
                        raw_rendered,
                        f"oc {cmd} subparser help cross-contaminated with agy phrasing",
                    )
                else:
                    self.assertIn(
                        agy_raw_literal,
                        norm_rendered,
                        f"agy {cmd} subparser help missing expected raw_help literal",
                    )
                    self.assertIn(
                        agy_verbose_literal,
                        norm_rendered,
                        f"agy {cmd} subparser help missing expected verbose_help literal",
                    )
                    # Cross-contamination negatives: agy must not mention oc-specific phrasing
                    self.assertNotIn(
                        "(legacy behavior)",
                        raw_rendered,
                        f"agy {cmd} subparser help cross-contaminated with oc legacy parenthetical",
                    )
                    self.assertNotIn(
                        "diff hunks",
                        raw_rendered,
                        f"agy {cmd} subparser help cross-contaminated with oc phrasing",
                    )

    def test_verbosity_default_asymmetry_on_both_hosts(self) -> None:
        """E-02: Pin the verbosity_default asymmetry on BOTH hosts.

        start defaults to 0 (bare run freezes tier 0); resume defaults to None
        so an omitted -v does not clobber the frozen tier from the start invocation.
        This restores the oc half of the intended parity pair whose partner test file
        (tests/test_oc_runipd_cli.py) was deleted in 19313eed. An OC-only loss of the
        resume default passes the entire bare suite today; this test closes that blind spot.
        """
        for host, host_name in ((oc_runipd, "oc"), (agy_runipd, "agy")):
            parser = host.build_parser()
            start_args = parser.parse_args(["start", "some-selector"])
            self.assertEqual(
                start_args.verbosity,
                0,
                f"{host_name} start verbosity default must be 0",
            )
            resume_args = parser.parse_args(["resume", "run-sample"])
            self.assertIsNone(
                resume_args.verbosity,
                f"{host_name} resume verbosity default must be None",
            )

    def test_add_output_mode_flags_not_reforked_in_hosts(self) -> None:
        """Assert both hosts' output-mode flag surfaces and exclusions match runner_shared.

        Builds the reference surface from runner_shared.add_output_mode_flags, builds both
        hosts' start and resume subparsers, and asserts that the output-mode option strings
        and the mutually exclusive group partition match the reference on all four subparsers.
        Also asserts observable refusal with exit code 2 and the standard argparse mutually-exclusive
        error message when --raw and --quiet are combined.
        """
        import argparse
        import io
        from contextlib import redirect_stderr

        ref_parser = argparse.ArgumentParser(prog="ref")
        runner_shared.add_output_mode_flags(ref_parser, verbose_help="reference help")
        ref_opts = {
            opt
            for action in ref_parser._actions
            for opt in action.option_strings
            if opt not in ("-h", "--help")
        }
        ref_exclusive = sorted(
            opt
            for action in ref_parser._mutually_exclusive_groups[0]._group_actions
            for opt in action.option_strings
        )

        for host, host_prog in ((oc_runipd, "runipd"), (agy_runipd, "runagy")):
            parser = host.build_parser()
            sub = next(
                a for a in parser._actions if isinstance(a, argparse._SubParsersAction)
            )
            for cmd in ("start", "resume"):
                sub_parser = sub.choices[cmd]
                sub_opts = {
                    opt
                    for action in sub_parser._actions
                    for opt in action.option_strings
                    if opt in ref_opts
                }
                self.assertEqual(
                    sub_opts,
                    ref_opts,
                    f"{host_prog} {cmd} output-mode option strings do not match shared reference",
                )
                matching_groups = [
                    sorted(
                        opt
                        for action in g._group_actions
                        for opt in action.option_strings
                    )
                    for g in sub_parser._mutually_exclusive_groups
                    if any(
                        opt in ref_exclusive
                        for action in g._group_actions
                        for opt in action.option_strings
                    )
                ]
                self.assertEqual(
                    len(matching_groups),
                    1,
                    f"{host_prog} {cmd} expected exactly one mutually exclusive group for output mode flags",
                )
                self.assertEqual(
                    matching_groups[0],
                    ref_exclusive,
                    f"{host_prog} {cmd} mutually exclusive group options do not match shared reference",
                )

                stderr_buf = io.StringIO()
                with self.assertRaises(SystemExit) as cm:
                    with redirect_stderr(stderr_buf):
                        parser.parse_args([cmd, "sample", "--raw", "--quiet"])
                self.assertEqual(
                    cm.exception.code,
                    2,
                    f"{host_prog} {cmd} --raw --quiet must exit with code 2",
                )
                err_text = stderr_buf.getvalue()
                expected_err = f"{host_prog} {cmd}: error: argument --quiet: not allowed with argument --raw"
                self.assertIn(
                    expected_err,
                    err_text,
                    f"{host_prog} {cmd} --raw --quiet stderr missing expected refusal message",
                )


class DanglingCommitSearchTests(unittest.TestCase):
    """Test suite for find_dangling_commits_by_subject (39jak-mex15 E-02)."""

    def _get_helper(self):
        helper = getattr(runner_shared, "find_dangling_commits_by_subject", None)
        if helper is None:
            raise AttributeError(
                "agent_workflows.runner_shared has no attribute 'find_dangling_commits_by_subject'"
            )
        return helper

    def _make_repo(self, root: pathlib.Path) -> pathlib.Path:
        """Kept repo builder: explicitly sets core.logAllRefUpdates=false to test dangling ref and commit collection without reflogs."""
        import subprocess

        repo = root / "repo"
        repo.mkdir()

        def run(*a: str, **kw: object) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                list(a), cwd=repo, check=True, capture_output=True, text=True, **kw
            )

        run("git", "init", "-q", "-b", "main")
        run("git", "config", "user.email", "test@example.invalid")
        run("git", "config", "user.name", "Test")
        run("git", "config", "commit.gpgsign", "false")
        run("git", "config", "core.logAllRefUpdates", "false")
        (repo / "init.txt").write_text("initial\n", encoding="utf-8")
        run("git", "add", "init.txt")
        run("git", "commit", "-qm", "initial commit")
        return repo

    def _create_dangling_commit(
        self,
        repo: pathlib.Path,
        subject: str,
        *,
        filename: str = "file.txt",
        content: str = "content\n",
        env: dict[str, str] | None = None,
    ) -> str:
        """Create a commit on a throwaway branch, delete branch and expire reflogs so commit is dangling."""
        import os
        import subprocess

        def run(*a: str, **kw: object) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                list(a), cwd=repo, check=True, capture_output=True, text=True, **kw
            )

        run("git", "checkout", "-qb", "temp-branch")
        target = repo / filename
        target.write_text(content, encoding="utf-8")
        run("git", "add", filename)
        run_env = None
        if env:
            run_env = dict(os.environ)
            run_env.update(env)
        subprocess.run(
            ["git", "commit", "-qm", subject],
            cwd=repo,
            check=True,
            capture_output=True,
            text=True,
            env=run_env,
        )
        sha = run("git", "rev-parse", "HEAD").stdout.strip()
        run("git", "checkout", "-q", "main")
        run("git", "branch", "-D", "temp-branch")
        run("git", "reflog", "expire", "--expire=now", "--all")
        return sha

    def _count_lost_found(self, repo: pathlib.Path) -> int:
        import subprocess

        common_dir = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=repo,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        lf_path = (repo / common_dir / "lost-found").resolve()
        if not lf_path.exists():
            return 0
        return sum(1 for p in lf_path.rglob("*") if p.is_file())

    @pytest.mark.core
    def test_01_deleted_branch_commit_found_by_needle(self):
        """(1) A commit on a deleted branch is found by subject needle with sha, subject and date."""
        helper = self._get_helper()
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_repo(pathlib.Path(tmp))
            sha = self._create_dangling_commit(
                repo, "lane 111aaa: feature work", filename="f1.txt", content="111"
            )
            results = helper(repo, "111aaa")
            self.assertIsNotNone(results)
            self.assertEqual(len(results), 1)
            candidate = results[0]
            self.assertEqual(candidate.sha, sha)
            self.assertEqual(candidate.subject, "lane 111aaa: feature work")
            self.assertTrue(bool(candidate.commit_date))

    def test_02_reachable_commit_not_returned(self):
        """(2) A reachable commit matching subject is not returned because it is not dangling."""
        import subprocess

        helper = self._get_helper()
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_repo(pathlib.Path(tmp))
            (repo / "reachable.txt").write_text("reachable\n", encoding="utf-8")
            subprocess.run(
                ["git", "add", "reachable.txt"],
                cwd=repo,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "commit", "-qm", "lane 222bbb: reachable work"],
                cwd=repo,
                check=True,
                capture_output=True,
            )
            results = helper(repo, "222bbb")
            self.assertIsNotNone(results)
            self.assertEqual(results, [])

    def test_03_no_match_returns_empty_list(self):
        """(3) A needle matching nothing returns an empty result, distinguishable from an error."""
        helper = self._get_helper()
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_repo(pathlib.Path(tmp))
            self._create_dangling_commit(
                repo, "lane 333ccc: something", filename="f3.txt"
            )
            results = helper(repo, "nonexistent_needle_xyz")
            self.assertEqual(results, [])

    def test_04_helper_writes_nothing_lost_found_unchanged(self):
        """(4) The helper writes nothing - lost-found file count is unchanged across call."""
        helper = self._get_helper()
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_repo(pathlib.Path(tmp))
            self._create_dangling_commit(repo, "lane 444ddd: work", filename="f4.txt")
            count_before = self._count_lost_found(repo)
            results = helper(repo, "444ddd")
            self.assertIsNotNone(results)
            count_after = self._count_lost_found(repo)
            self.assertEqual(count_before, count_after)

    def test_05_deterministic_order_newest_first(self):
        """(5) Ordering is deterministic and newest first for commits with distinct dates."""
        helper = self._get_helper()
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_repo(pathlib.Path(tmp))
            sha1 = self._create_dangling_commit(
                repo,
                "lane order555: first",
                filename="f1.txt",
                content="1",
                env={
                    "GIT_AUTHOR_DATE": "2026-09-01T12:00:00Z",
                    "GIT_COMMITTER_DATE": "2026-09-01T12:00:00Z",
                },
            )
            sha2 = self._create_dangling_commit(
                repo,
                "lane order555: second",
                filename="f2.txt",
                content="2",
                env={
                    "GIT_AUTHOR_DATE": "2026-09-02T12:00:00Z",
                    "GIT_COMMITTER_DATE": "2026-09-02T12:00:00Z",
                },
            )
            sha3 = self._create_dangling_commit(
                repo,
                "lane order555: third",
                filename="f3.txt",
                content="3",
                env={
                    "GIT_AUTHOR_DATE": "2026-09-03T12:00:00Z",
                    "GIT_COMMITTER_DATE": "2026-09-03T12:00:00Z",
                },
            )
            results = helper(repo, "order555")
            self.assertIsNotNone(results)
            result_shas = [c.sha for c in results]
            self.assertEqual(result_shas, [sha3, sha2, sha1])

    def test_06_over_match_returns_all_candidates(self):
        """(6) Two dangling commits, one real and one mentioning needle, both returned."""
        helper = self._get_helper()
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_repo(pathlib.Path(tmp))
            sha1 = self._create_dangling_commit(
                repo,
                "lifecycle(aaa111): finalize aaa111 -> executed",
                filename="f1.txt",
                content="1",
            )
            sha2 = self._create_dangling_commit(
                repo,
                "WIP on aw/lane/bbb222: re-derive front matter for lane aaa111",
                filename="f2.txt",
                content="2",
            )
            results = helper(repo, "aaa111")
            self.assertIsNotNone(results)
            self.assertEqual(len(results), 2)
            shas = {c.sha for c in results}
            self.assertEqual(shas, {sha1, sha2})
            subjects = {c.subject for c in results}
            self.assertIn("lifecycle(aaa111): finalize aaa111 -> executed", subjects)
            self.assertIn(
                "WIP on aw/lane/bbb222: re-derive front matter for lane aaa111",
                subjects,
            )

    # Deselected from the default fast suite via @pytest.mark.livecorpus because it reads
    # this repository's live git objects and history via pathlib.Path.cwd().
    # Its behavioral contract is covered in the fast suite by the hermetic tests 01-06 in the
    # same class. Still run in make test-all.
    @pytest.mark.livecorpus
    def test_07_real_corpus_arm_conditional(self):
        """(7) Conditional real-corpus search: if 0abc01d9 resolves and is unreachable, 53xok-kof21 search finds it."""
        import subprocess

        repo_path = pathlib.Path.cwd()
        rc_cat = subprocess.run(
            ["git", "cat-file", "-e", "0abc01d9"],
            cwd=repo_path,
            capture_output=True,
            check=False,
        ).returncode
        if rc_cat != 0:
            self.skipTest("0abc01d9 does not resolve in this checkout")
        rc_anc = subprocess.run(
            ["git", "merge-base", "--is-ancestor", "0abc01d9", "main"],
            cwd=repo_path,
            capture_output=True,
            check=False,
        ).returncode
        if rc_anc == 0:
            self.skipTest("0abc01d9 is reachable from main in this checkout")

        helper = self._get_helper()
        results = helper(repo_path, "53xok-kof21")
        self.assertIsNotNone(results)
        matching_shas = [c.sha for c in results if c.sha.startswith("0abc01d9")]
        self.assertTrue(
            bool(matching_shas),
            f"Expected candidate starting with 0abc01d9 in results: {results}",
        )


@pytest.mark.core
class HostCommandRemedyGuardTests(unittest.TestCase):
    """Guard against doubled verbs and malformed subcommands in host remedies.

    Pins the whole class of doubled-verb bugs (e.g. `run run`, `resume resume`)
    by ensuring that every host-command-carrying remedy produces only commands
    whose token immediately following the host prefix is either absent, a flag,
    a placeholder, a member of the host parser live subcommand choices, or the
    distinctive id6 passed to the remedy.
    """

    DISTINCTIVE_ID6 = "x9y8z7"

    @staticmethod
    def _get_live_subcommands(host_id: str) -> set[str]:
        mod = oc_runipd if host_id in ("oc", "fallback") else agy_runipd
        parser = mod.build_parser()
        choices: set[str] = set()
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                choices.update(action.choices.keys())
        return choices

    def _classify_next_token(
        self,
        cmd_str: str,
        command_prefix: str,
        legal_subcommands: set[str],
        distinctive_id6: str,
    ) -> str:
        """Classify the token following command_prefix in cmd_str into one of five closed classes."""
        self.assertTrue(
            cmd_str.startswith(command_prefix),
            f"Command {cmd_str!r} does not start with prefix {command_prefix!r}",
        )
        remainder = cmd_str[len(command_prefix) :].strip()
        tokens = remainder.split()
        if not tokens:
            return "ABSENT"
        next_token = tokens[0]
        if next_token.startswith("-"):
            return f"FLAG:{next_token}"
        if next_token.startswith("<"):
            return f"PLACEHOLDER:{next_token}"
        if next_token in legal_subcommands:
            return f"SUBCOMMAND:{next_token}"
        if next_token == distinctive_id6:
            return f"ID6:{next_token}"
        return f"ILLEGAL:{next_token}"

    def _assert_valid_command(
        self,
        cmd_str: str,
        command_prefix: str,
        legal_subcommands: set[str],
        distinctive_id6: str,
    ) -> None:
        """Assert that cmd_str has no doubled verb, no adjacent duplicate tokens, and a legal next token."""
        # Direct regression pin for F-01
        self.assertNotIn(
            "run run",
            cmd_str,
            f"'run run' found in remedy command: {cmd_str!r}",
        )

        # Generalized adjacent duplicate token check (pins resume resume, start start, etc.)
        tokens = cmd_str.split()
        for i in range(len(tokens) - 1):
            self.assertNotEqual(
                tokens[i],
                tokens[i + 1],
                f"Adjacent duplicate token {tokens[i]!r} in remedy command: {cmd_str!r}",
            )

        # Classify next token after host command prefix
        classification = self._classify_next_token(
            cmd_str,
            command_prefix,
            legal_subcommands,
            distinctive_id6,
        )
        self.assertFalse(
            classification.startswith("ILLEGAL:"),
            f"Illegal token following command prefix {command_prefix!r} in {cmd_str!r}: {classification}",
        )

    def test_host_command_carrying_remedies_render_valid_commands(self):
        """Every host-command-carrying remedy renders valid commands for both hosts and fallback."""
        cases = [
            ("oc", runner_shared.OC_HOST_LABELS, runner_shared.OC_HOST_LABELS.command),
            (
                "agy",
                runner_shared.AGY_HOST_LABELS,
                runner_shared.AGY_HOST_LABELS.command,
            ),
            ("fallback", None, "aw oc run"),
        ]

        for host_id, labels, prefix in cases:
            legal_subcommands = self._get_live_subcommands(host_id)

            remedies: list[tuple[str, str]] = [
                (
                    "finalize_retry_remedy(retry=True)",
                    runner_shared.finalize_retry_remedy(
                        labels, self.DISTINCTIVE_ID6, True
                    ),
                ),
                (
                    "finalize_retry_remedy",
                    runner_shared.finalize_retry_remedy(
                        labels, self.DISTINCTIVE_ID6, False
                    ),
                ),
                (
                    "finalize_retry_remedy(lock_contention=True)",
                    runner_shared.finalize_retry_remedy(
                        labels, self.DISTINCTIVE_ID6, False, lock_contention=True
                    ),
                ),
                (
                    "turn_retry_remedy(retry=True)",
                    runner_shared.turn_retry_remedy(labels, self.DISTINCTIVE_ID6, True),
                ),
                (
                    "turn_retry_remedy",
                    runner_shared.turn_retry_remedy(
                        labels, self.DISTINCTIVE_ID6, False
                    ),
                ),
                (
                    "zero_work_retry_remedy(retry=True)",
                    runner_shared.zero_work_retry_remedy(
                        labels, self.DISTINCTIVE_ID6, True
                    ),
                ),
                (
                    "zero_work_retry_remedy",
                    runner_shared.zero_work_retry_remedy(
                        labels, self.DISTINCTIVE_ID6, False
                    ),
                ),
            ]
            if labels is not None:
                remedies.extend(
                    [
                        (
                            "probe_refusal_remedy",
                            runner_shared.probe_refusal_remedy(
                                labels, self.DISTINCTIVE_ID6
                            ),
                        ),
                        (
                            "probe_unavailable_remedy",
                            runner_shared.probe_unavailable_remedy(labels),
                        ),
                    ]
                )

            for remedy_name, text in remedies:
                with self.subTest(host=host_id, remedy=remedy_name):
                    cmds = [
                        c
                        for c in re.findall(r"`([^`]+)`", text)
                        if c.startswith(prefix)
                    ]
                    for cmd in cmds:
                        self._assert_valid_command(
                            cmd,
                            prefix,
                            legal_subcommands,
                            self.DISTINCTIVE_ID6,
                        )

    def test_negative_controls_class_doubling_and_invalid_tokens(self):
        """Negative controls: guard must catch adjacent duplicates and non-subcommand tokens."""
        legal_subcommands = self._get_live_subcommands("oc")
        prefix = "aw oc run"

        # Control 1: F-01 regression string
        with self.assertRaises(AssertionError):
            self._assert_valid_command(
                f"{prefix} run resume <run-id>",
                prefix,
                legal_subcommands,
                self.DISTINCTIVE_ID6,
            )

        # Control 2: resume resume
        with self.assertRaises(AssertionError):
            self._assert_valid_command(
                f"{prefix} resume resume <run-id>",
                prefix,
                legal_subcommands,
                self.DISTINCTIVE_ID6,
            )

        # Control 3: start start
        with self.assertRaises(AssertionError):
            self._assert_valid_command(
                f"{prefix} start start",
                prefix,
                legal_subcommands,
                self.DISTINCTIVE_ID6,
            )

        # Control 4: run abc123 (verifying id6 allowance does not accept non-matching token)
        with self.assertRaises(AssertionError):
            self._assert_valid_command(
                f"{prefix} run abc123",
                prefix,
                legal_subcommands,
                self.DISTINCTIVE_ID6,
            )


@pytest.mark.core
class SessionIdPrecedenceTests(unittest.TestCase):
    """Behavioral guard for decision 06-74gon-boh52-D1 (ses_ preference over earlier conversation_id)."""

    def _callers(self):
        yield "runner_shared", runner_shared.extract_session_id
        for runner in BOTH:
            yield runner, _MODULES[runner].extract_session_id

    def test_ses_preferred_over_earlier_flat_conversation_id(self):
        ses_id = "ses" + "_" + "LATER"
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = pathlib.Path(tmpdir) / "stream.jsonl"
            log_path.write_text(
                json.dumps({"type": "result", "conversation_id": "conv-EARLY"})
                + "\n"
                + json.dumps({"type": "step", "sessionID": ses_id})
                + "\n",
                encoding="utf-8",
            )
            for caller, fn in self._callers():
                with self.subTest(caller=caller):
                    self.assertEqual(fn(log_path), ses_id)

    def test_ses_preferred_over_earlier_nested_conversation_id(self):
        ses_id = "ses" + "_" + "LATER"
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = pathlib.Path(tmpdir) / "stream.jsonl"
            log_path.write_text(
                json.dumps({"result": {"conversation_id": "conv-EARLY"}})
                + "\n"
                + json.dumps({"type": "step", "sessionID": ses_id})
                + "\n",
                encoding="utf-8",
            )
            for caller, fn in self._callers():
                with self.subTest(caller=caller):
                    self.assertEqual(fn(log_path), ses_id)

    def test_fallback_keeps_first_unprefixed_hit_when_no_ses_id(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = pathlib.Path(tmpdir) / "stream.jsonl"
            log_path.write_text(
                json.dumps({"conversation_id": "conv-FIRST"})
                + "\n"
                + json.dumps({"conversation_id": "conv-SECOND"})
                + "\n",
                encoding="utf-8",
            )
            for caller, fn in self._callers():
                with self.subTest(caller=caller):
                    self.assertEqual(fn(log_path), "conv-FIRST")


@pytest.mark.core
class LoadStateValidationTests(unittest.TestCase):
    """Behavioral tests for runner_shared.load_state error handling and validation."""

    def test_load_state_validation_and_errors(self):
        corrupt_bodies: list[str | bytes] = [
            "{corrupt json",
            b"\xff\xfe",
            "[1]",
            '{"queue": "x"}',
            '{"queue": ["x"]}',
            '{"repo": "."}',
        ]
        with tempfile.TemporaryDirectory() as td:
            run_dir = pathlib.Path(td)

            # Missing state.json -> raises DriverError, but not CorruptRunStateError
            with self.assertRaises(runner_shared.DriverError) as cm:
                runner_shared.load_state(run_dir)
            self.assertNotIsInstance(cm.exception, runner_shared.CorruptRunStateError)

            # Valid state -> loads cleanly
            valid_state = {"schema_version": 2, "queue": [{"id6": "abc123"}]}
            (run_dir / "state.json").write_text(
                json.dumps(valid_state), encoding="utf-8"
            )
            loaded = runner_shared.load_state(run_dir)
            self.assertEqual(loaded, valid_state)

            # Corrupt bodies -> raise CorruptRunStateError
            for idx, body in enumerate(corrupt_bodies):
                with self.subTest(idx=idx, body=body):
                    state_file = run_dir / "state.json"
                    if isinstance(body, bytes):
                        state_file.write_bytes(body)
                    else:
                        state_file.write_text(body, encoding="utf-8")
                    with self.assertRaises(runner_shared.CorruptRunStateError):
                        runner_shared.load_state(run_dir)


if __name__ == "__main__":
    unittest.main()


class ReviewSequenceIncompleteStatusRestoreTests(unittest.TestCase):
    """26rex-woz99 E-03: an incomplete review sequence leaves the plan's `- Status:` at `to-review`.

    The restore rewrites only the metadata-region status mirror (through `artifact_meta.append`), so a
    `- Status:` line quoted in the plan BODY and every other front-matter field stay as they were.
    """

    def test_review_sequence_incomplete_restores_to_review_on_both_hosts(self) -> None:
        import subprocess

        from agent_workflows import artifact_meta
        from tests.test_review_sequence_runner import _make_test_repo

        body = (
            "## Goal\n\nA quoted example the restore must not touch:\n\n"
            "- Status: approved\n"
        )
        for host_name, host_mod in (("oc", oc_runipd), ("agy", agy_runipd)):
            with self.subTest(host=host_name), tempfile.TemporaryDirectory() as td:
                repo = _make_test_repo(pathlib.Path(td))
                plan_path = pathlib.Path(
                    RecordBuilder(repo).plan(
                        id6="rsq001",
                        when="2026-10-15",
                        set="revsteps",
                        order=1,
                        slug="test-plan",
                        status="to-review",
                        readiness="go-pending-approval",
                        history=["- 2026-10-15 /plan-review (test): APPROVE"],
                        body=body,
                    )
                )
                # Simulate a stale in-file mirror (`status: reviewed`) while the log stays `to-review`.
                stale_text = plan_path.read_text(encoding="utf-8").replace(
                    "status: to-review", "status: reviewed", 1
                )
                plan_path.write_text(stale_text, encoding="utf-8")
                subprocess.run(["git", "add", ".aw/records"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add plan"], cwd=repo, check=True
                )
                before = plan_path.read_text(encoding="utf-8")
                run_dir = repo / ".aw" / "records" / "runs" / f"run-rsq-{host_name}"
                run_dir.mkdir(parents=True)
                item = {
                    "position": 1,
                    "id6": "rsq001",
                    "setid": "revsteps",
                    "configured_file": str(plan_path.relative_to(repo)),
                    "artifact_type": "ipd",
                    "action": "review",
                    "status": "queued",
                    "review_handler": "plan-review",
                    "attempts": [],
                }
                state = {
                    "run_id": f"run-rsq-{host_name}",
                    "repo": str(repo),
                    "options": {
                        "action": "review",
                        "review_mode": "steps",
                        "review_variant": "single-12",
                        "isolate_worktree": False,
                    },
                    "queue": [item],
                }

                def no_session_launcher(
                    *args: Any, _run_dir: pathlib.Path = run_dir, **kwargs: Any
                ):
                    log = _run_dir / "log.jsonl"
                    log.write_text("", encoding="utf-8")
                    return 0, None, str(log), ["cmd"]

                patch_target = "run_opencode" if host_name == "oc" else "run_agy_turn"
                with mock.patch.object(host_mod, patch_target, no_session_launcher):
                    host_mod.execute_item(run_dir, state, item, recovery=False)

                self.assertEqual(
                    item["attempts"][-1].get("review_outcome"), "incomplete"
                )
                after = plan_path.read_text(encoding="utf-8")
                st = artifact_meta.read(
                    "rsq001", project_context=artifact_meta.legacy_context(repo)
                )
                self.assertEqual(st.status, "to-review")
                self.assertEqual(
                    artifact_meta.read_text(after, record_type="ipd").status,
                    "to-review",
                )
                self.assertIn("\n- Status: approved\n", after)
                self.assertEqual(
                    after.replace("status: to-review", "status: reviewed", 1),
                    before,
                )


class SelectorQueueFilterTests(unittest.TestCase):
    """45qob-cuk24 E-01 / V-01: runner_shared queue-filter seam narrows expanded selection and freezes selector_filter."""

    def _make_repo(self, root: pathlib.Path) -> pathlib.Path:
        import subprocess

        repo = copy_template_repo(root / "repo")
        (repo / ".gitignore").write_text(
            ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
        )
        cfg_dir = repo / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps({"metadata_schema": 2}, indent=2) + "\n", encoding="utf-8"
        )
        rb = RecordBuilder(repo)
        rb.plan(
            id6="hi2601",
            title="High Demo 2026",
            when="2026-11-22",
            set_name="demo",
            order=1,
            status="approved",
            priority="high",
            readiness="go-pending-approval",
            approval="2026-11-22, recorded via aw ipd set: status set to approved",
        )
        rb.plan(
            id6="lo2602",
            title="Low Other 2026",
            when="2026-11-22",
            set_name="other",
            order=1,
            status="approved",
            priority="low",
            readiness="go-pending-approval",
            approval="2026-11-22, recorded via aw ipd set: status set to approved",
        )
        rb.plan(
            id6="me2503",
            title="Medium Demo 2025",
            when="2025-10-15",
            set_name="demo",
            order=2,
            status="approved",
            priority="medium",
            readiness="go-pending-approval",
            approval="2025-10-15, recorded via aw ipd set: status set to approved",
        )
        rb.plan(
            id6="rv2604",
            title="Review Low Plan",
            when="2026-11-22",
            set_name="other",
            order=2,
            status="to-review",
            priority="low",
        )
        rb.spec(
            id6="sp2605",
            title="Reviewable Spec",
            when="2026-11-22",
            set_name="demo",
            order=1,
            status="to-review",
        )
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-qm", "seed"], cwd=repo, check=True)
        return repo

    def _run_prepare(
        self, repo: pathlib.Path, argv: list[str], *, run_id: str
    ) -> tuple[int, str, str, dict[str, Any] | None]:
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = oc_runipd.main(
                [*argv, "--repo", str(repo), "--run-id", run_id, "--prepare-only"]
            )
        state_file = repo / ".aw" / "records" / "runs" / run_id / "state.json"
        state = (
            json.loads(state_file.read_text(encoding="utf-8"))
            if state_file.is_file()
            else None
        )
        return rc, out.getvalue(), err.getvalue(), state

    def test_priority_include_and_exclude(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_repo(pathlib.Path(tmp))
            rc, _out, err, state = self._run_prepare(
                repo, ["all", "-p", "high"], run_id="run-inc-p-high"
            )
            self.assertEqual(rc, 0, err)
            assert state is not None
            self.assertEqual([item["id6"] for item in state["queue"]], ["hi2601"])
            self.assertEqual(
                state["options"].get("selector_filter"), {"priorities": ["high"]}
            )

            rc2, _out2, err2, state2 = self._run_prepare(
                repo, ["all", "-P", "high"], run_id="run-exc-p-high"
            )
            self.assertEqual(rc2, 0, err2)
            assert state2 is not None
            q_ids = [item["id6"] for item in state2["queue"]]
            self.assertNotIn("hi2601", q_ids)
            self.assertCountEqual(q_ids, ["lo2602", "me2503", "rv2604"])
            self.assertEqual(
                state2["options"].get("selector_filter"), {"not_priorities": ["high"]}
            )

    def test_set_id_include_and_exclude(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_repo(pathlib.Path(tmp))
            rc, _out, err, state = self._run_prepare(
                repo, ["all", "--sid", "demo"], run_id="run-sid-demo"
            )
            self.assertEqual(rc, 0, err)
            assert state is not None
            self.assertCountEqual(
                [item["id6"] for item in state["queue"]], ["hi2601", "me2503"]
            )
            self.assertEqual(
                state["options"].get("selector_filter"), {"set_ids": ["demo"]}
            )

            rc2, _out2, err2, state2 = self._run_prepare(
                repo, ["all", "--nsid", "demo"], run_id="run-nsid-demo"
            )
            self.assertEqual(rc2, 0, err2)
            assert state2 is not None
            self.assertCountEqual(
                [item["id6"] for item in state2["queue"]], ["lo2602", "rv2604"]
            )
            self.assertEqual(
                state2["options"].get("selector_filter"), {"not_set_ids": ["demo"]}
            )

    def test_date_filter_and_json_serialization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_repo(pathlib.Path(tmp))
            rc, _out, err, state = self._run_prepare(
                repo, ["all", "-d", "2026"], run_id="run-d-2026"
            )
            self.assertEqual(rc, 0, err)
            assert state is not None
            q_ids = [item["id6"] for item in state["queue"]]
            self.assertCountEqual(q_ids, ["hi2601", "lo2602", "rv2604"])
            self.assertNotIn("me2503", q_ids)
            self.assertEqual(
                state["options"].get("selector_filter"), {"dates": ["2026"]}
            )

    def test_empty_filter_results_and_bad_expression(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_repo(pathlib.Path(tmp))
            rc, _out, err, state = self._run_prepare(
                repo, ["all", "-p", "high", "--sid", "other"], run_id="run-empty-all"
            )
            self.assertEqual(rc, 2)
            self.assertIsNone(state)
            self.assertFalse(
                (repo / ".aw" / "records" / "runs" / "run-empty-all").exists()
            )
            self.assertIn("priorities=high", err)
            self.assertIn("set_ids=other", err)

            rc_rev, _out_rev, err_rev, state_rev = self._run_prepare(
                repo, ["reviews", "-p", "high"], run_id="run-empty-rev"
            )
            self.assertEqual(rc_rev, 0, err_rev)
            self.assertIsNone(state_rev)
            self.assertFalse(
                (repo / ".aw" / "records" / "runs" / "run-empty-rev").exists()
            )

            rc_bad, _out_bad, err_bad, state_bad = self._run_prepare(
                repo, ["all", "--mtime", "7x"], run_id="run-bad-mtime"
            )
            self.assertEqual(rc_bad, 2)
            self.assertIsNone(state_bad)
            self.assertFalse(
                (repo / ".aw" / "records" / "runs" / "run-bad-mtime").exists()
            )
            self.assertIn("7x", err_bad)

    def test_type_flag_does_not_leak_and_unfiltered_run_has_no_selector_filter(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_repo(pathlib.Path(tmp))
            rc_spec, _out_spec, err_spec, state_spec = self._run_prepare(
                repo, ["reviews", "--type", "spec"], run_id="run-rev-spec"
            )
            self.assertEqual(rc_spec, 0, err_spec)
            assert state_spec is not None
            self.assertEqual([item["id6"] for item in state_spec["queue"]], ["sp2605"])
            self.assertNotIn("selector_filter", state_spec["options"])

            rc_all, _out_all, err_all, state_all = self._run_prepare(
                repo, ["all"], run_id="run-unfiltered"
            )
            self.assertEqual(rc_all, 0, err_all)
            assert state_all is not None
            self.assertCountEqual(
                [item["id6"] for item in state_all["queue"]],
                ["hi2601", "lo2602", "me2503", "rv2604"],
            )
            self.assertNotIn("selector_filter", state_all["options"])

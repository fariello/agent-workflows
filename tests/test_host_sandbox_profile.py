"""Self-tests for the OPTIONAL hardened OS-sandbox execution profile (wtiso-07 `66moy-pap31`).

Covers 87xez-fut48 Section 8 "Phase 6" with Sections 1, 4 and 6 Layer 4:

- E-01/E-02 the host capability contract and its EXECUTED (never inspected) probe;
- E-03/E-04 the writable/read-only/inaccessible partition and the read-only git common dir;
- E-05 wrapping the worker argv while leaving the default launch path untouched;
- E-06/E-10 fail-closed dispatch when hard mode is requested but unavailable;
- E-07 read-only discovery then write execution;
- E-08/E-09 the two ADVERSARIAL guarantees: the OS (not policy) denies a worker write to the
  control root / main worktree / sibling lane, and denies git-common-dir mutation while the
  DRIVER's own commit still succeeds.

The adversarial tests are skipped where the EXECUTED probe says the host cannot enforce a
sandbox. That skip is an honest CI outcome, never acceptance evidence: per the plan, a skip
leaves the guarantee UNVERIFIED on that machine.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock
from pathlib import Path

from agent_workflows import host_sandbox_profile as hsp
from agent_workflows.host_sandbox_profile import (
    HardModeUnavailableError,
    HostSandboxCapabilities,
    SandboxPlan,
    SandboxProfileError,
    build_sandbox_plan,
    detect_host_capabilities,
    enter_sandbox,
    landlock_bootstrap_source,
    run_discovery_then_execution,
    select_execution_profile,
)

CONTRACT_FIELDS = (
    "supports_inline_permissions",
    "supports_read_only_phase",
    "supports_session_resume",
    "emits_structured_tool_events",
    "emits_child_permission_events",
    "supports_process_tree_kill",
    "supports_os_sandbox",
    # 39bij-ram60 E-01: the runner-safety capabilities. Appended here because this tuple - not
    # dataclass introspection - drives `test_every_contract_field_exists_and_defaults_false`
    # and `test_to_dict_snapshots_the_contract`, so a field absent from it carries NO
    # default-False or snapshot guarantee while the suite stays green.
    "supports_commit_gateway",
    "supports_fresh_verifier_session",
    "supports_deny_tcp_port",
    "supports_egress_filtering",
    "supports_kiro_v3_contract",
)


#: The environment keys the bwrap stub is driven through. Saved and restored around every use so a
#: failing row cannot leak a mode into a later test in the same process.
_STUB_ENV = ("AW_STUB_BWRAP_MODE", "AW_STUB_BWRAP_RECORD")


def _linux_userns_available() -> bool:
    """The SAME executed-attempt probe `detect_host_capabilities` uses (E-02/E-08).

    Deliberately NOT a sysctl or binary-presence check: on the host this phase was written
    on, `unprivileged_userns_clone=1`, `max_user_namespaces=514277`, and both `unshare` and
    `bwrap` were installed, yet no user namespace could be created. Sharing one probe makes
    it impossible for the skip decision and the reported capability to disagree.
    """
    return hsp.os_sandbox_available()


_SANDBOX_REASON = (
    "requires the certified Linux OS sandbox; this host's EXECUTED probe reports it "
    "cannot enforce one, so the OS-denial guarantee is UNVERIFIED here: "
)


def _skip_reason() -> str:
    return _SANDBOX_REASON + repr(hsp.os_sandbox_probe_notes())


def _git(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=str(cwd), capture_output=True, text=True, check=False
    )


class CapabilityContractTests(unittest.TestCase):
    """E-01: the 87xez-fut48 Layer 4 contract, fail-closed by default."""

    def test_every_contract_field_exists_and_defaults_false(self):
        caps = HostSandboxCapabilities()
        for name in CONTRACT_FIELDS:
            with self.subTest(field=name):
                self.assertIs(
                    getattr(caps, name),
                    False,
                    f"{name} must default False so an unprobed host claims nothing",
                )

    def test_to_dict_snapshots_the_contract(self):
        snap = HostSandboxCapabilities(platform="linux").to_dict()
        for name in CONTRACT_FIELDS:
            self.assertIn(name, snap)
        self.assertEqual(snap["platform"], "linux")


class CapabilityProbeTests(unittest.TestCase):
    """E-02: the probe must ATTEMPT, not inspect."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def setUp(self):
        self._saved_cache = hsp._SANDBOX_PROBE_CACHE
        self._saved_ladder = hsp._SANDBOX_LADDER

    def tearDown(self):
        hsp._SANDBOX_PROBE_CACHE = self._saved_cache
        hsp._SANDBOX_LADDER = self._saved_ladder

    def test_unproven_platforms_report_no_sandbox(self):
        for platform in ("windows", "darwin", "win32", "aix"):
            with self.subTest(platform=platform):
                caps = detect_host_capabilities("opencode", platform)
                self.assertFalse(caps.supports_os_sandbox)
                self.assertIsNone(caps.sandbox_mechanism)

    def test_report_matches_the_actual_attempt(self):
        """The reported capability must equal what a real jail attempt achieves."""
        reported = detect_host_capabilities("opencode").supports_os_sandbox
        hsp._SANDBOX_PROBE_CACHE = None
        actually_worked = hsp._probe_linux_sandbox(force=True)[0] is not None
        self.assertEqual(
            reported,
            actually_worked,
            "supports_os_sandbox must reflect an EXECUTED jail attempt",
        )

    def test_probe_is_not_sysctl_or_binary_presence(self):
        """Forcing every ATTEMPT to fail must flip the capability to False.

        The permissive sysctls and the installed binaries are untouched, so a probe that
        merely inspected them would still report True. This is the fail-OPEN direction the
        design forbids.
        """
        hsp._SANDBOX_PROBE_CACHE = None
        hsp._SANDBOX_LADDER = tuple(
            (name, lambda: (False, "attempt forced to fail"))
            for name, _ in self._saved_ladder
        )
        caps = detect_host_capabilities("opencode")
        self.assertFalse(caps.supports_os_sandbox)
        self.assertIsNone(caps.sandbox_mechanism)
        if Path("/proc/sys/user/max_user_namespaces").exists():
            raw = Path("/proc/sys/user/max_user_namespaces").read_text().strip()
            self.assertTrue(
                raw.isdigit(),
                "sysctl remained readable, so an inspection-based probe would have lied",
            )

    def test_a_raising_probe_is_treated_as_unavailable(self):
        def boom():
            raise RuntimeError("probe exploded")

        hsp._SANDBOX_PROBE_CACHE = None
        hsp._SANDBOX_LADDER = (("landlock", boom),)
        self.assertFalse(detect_host_capabilities("opencode").supports_os_sandbox)


class ProbeMustProveDenialTests(unittest.TestCase):
    """Regressions found at independent verification: a rung must ENFORCE, not merely launch.

    Both cases below are fail-OPEN, the direction 87xez-fut48 Section 8 Phase 6.3 forbids: they
    would GRANT hardened mode (and publish its guarantees) on a host with no real boundary.
    """

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def setUp(self):
        self._saved_cache = hsp._SANDBOX_PROBE_CACHE
        self._saved_ladder = hsp._SANDBOX_LADDER

    def tearDown(self):
        hsp._SANDBOX_PROBE_CACHE = self._saved_cache
        hsp._SANDBOX_LADDER = self._saved_ladder

    def test_bare_userns_is_never_a_proven_sandbox_rung(self):
        """`unshare -Umr` restricts NO path, so it must never report a sandbox."""
        ok, note = hsp._probe_userns()
        self.assertFalse(ok, "a bare user namespace enforces no per-path partition")
        self.assertIn("no per-path partition", note)

    def test_enter_sandbox_refuses_the_unenforcing_userns_mechanism(self):
        """Even if a caller forces mechanism='userns', no unenforcing launcher is returned.

        The old behavior returned ["unshare", "-Umr", "--", *argv] - an argv that names
        none of the plan's writable/read-only/inaccessible paths, so the control root, main
        worktree, sibling lanes and git common dir all stayed writable while the caller
        believed hardened mode was active.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            lane = root / "lane"
            scratch = lane / ".scratch"
            scratch.mkdir(parents=True)
            plan = build_sandbox_plan(
                lane_worktree=lane,
                lane_scratch=scratch,
                control_root=root / "control",
                main_worktree=root / "main",
                toolchain_roots=["/usr"],
            )
            caps = HostSandboxCapabilities(
                platform="linux",
                supports_os_sandbox=True,
                sandbox_mechanism="userns",
            )
            with self.assertRaises(HardModeUnavailableError):
                enter_sandbox(["worker"], plan, caps, cwd=lane, scratch_dir=scratch)

    def test_a_userns_only_host_does_not_get_hardened_mode(self):
        """End to end: a host whose ONLY working rung is userns must FAIL CLOSED."""
        hsp._SANDBOX_PROBE_CACHE = None
        hsp._SANDBOX_LADDER = (
            ("landlock", lambda: (False, "no landlock")),
            ("bwrap", lambda: (False, "bwrap not installed")),
            ("userns", hsp._probe_userns),
        )
        caps = detect_host_capabilities("opencode")
        self.assertFalse(
            caps.supports_os_sandbox,
            "a userns-only host has no write boundary and must not report a sandbox",
        )
        self.assertIsNone(caps.sandbox_mechanism)
        with self.assertRaises(HardModeUnavailableError):
            select_execution_profile("hardened", caps)

    def test_every_proven_rung_enforces_the_plan_partition(self):
        """A rung may only be proven if `enter_sandbox` can express the partition for it."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            lane = root / "lane"
            scratch = lane / ".scratch"
            scratch.mkdir(parents=True)
            plan = build_sandbox_plan(
                lane_worktree=lane,
                lane_scratch=scratch,
                control_root=root / "control",
                main_worktree=root / "main",
                toolchain_roots=["/usr"],
            )
            argv = ["worker", "--go"]
            for mechanism, probe in hsp._SANDBOX_LADDER:
                ok, _ = probe()
                if not ok:
                    continue
                caps = HostSandboxCapabilities(
                    platform="linux",
                    supports_os_sandbox=True,
                    sandbox_mechanism=mechanism,
                )
                wrapped = enter_sandbox(argv, plan, caps, cwd=lane, scratch_dir=scratch)
                blob = " ".join(wrapped)
                if wrapped[0] == sys.executable:
                    blob += Path(wrapped[1]).read_text(encoding="utf-8")
                with self.subTest(mechanism=mechanism):
                    self.assertIn(
                        str(lane.resolve()),
                        blob,
                        f"the {mechanism} launcher must name the writable lane",
                    )

    #: (case, the stub launcher's mode, the verdict the probe MUST return, why this row exists)
    #:
    #: THE STUB IS THE LOAD-BEARING PATH, DELIBERATELY. The real `bwrap` cannot create a user
    #: namespace on most CI machines and on the host this was written on ("setting up uid map:
    #: Permission denied"), so a test that drove only the real binary would SKIP everywhere and
    #: guard nothing. Each row instead puts a launcher named `bwrap` on PATH that EXISTS, parses
    #: the probe's real argv, and `execv`s the real checker child exactly as the genuine launcher
    #: does - differing ONLY in whether it actually enforces the boundary it was asked for.
    BWRAP_STUB_MODES = (
        (
            "the helper EXISTS and launches cleanly but enforces NOTHING",
            "permissive",
            False,
            "THE FAIL-OPEN DIRECTION, AND THE WHOLE REASON THIS TEST EXISTS. A `--bind / /` jail "
            "launches exactly as cleanly as a `--ro-bind / /` one, so any probe keyed on the "
            "helper being installed, or on the launcher merely exiting 0, reports `supported` "
            "for a host with no boundary at all - and every hardened-mode guarantee downstream "
            "is then published over nothing. An implementation that inspects presence fails HERE",
        ),
        (
            "the helper EXISTS and the outside write is genuinely REFUSED",
            "enforcing",
            True,
            "THE INVERSE, which is what stops the row above from being satisfiable by a probe "
            "that answers `unsupported` unconditionally. Same binary, same argv, same child: "
            "ONLY the observed denial differs, so the pair isolates the denial as the "
            "discriminator rather than anything about the environment",
        ),
    )

    #: A fake `bwrap` that is indistinguishable from the real one up to ENFORCEMENT. It records what
    #: it was asked to bind (so a probe that stopped passing a real bind set is caught), then either
    #: makes every sibling of the writable root unwritable (`enforcing`) or leaves the filesystem
    #: wide open (`permissive`), and `execv`s the probe's own checker script either way.
    _BWRAP_STUB = textwrap.dedent(
        '''\
        #!/usr/bin/env python3
        """A test double for `bwrap`: launches identically, enforces only on request."""
        import json, os, stat, sys

        argv = sys.argv[1:]
        mode = os.environ["AW_STUB_BWRAP_MODE"]
        bound = [argv[i + 1] for i, a in enumerate(argv) if a == "--bind" and i + 1 < len(argv)]
        child = None
        for index, a in enumerate(argv):
            if os.path.basename(a).startswith("python") and os.access(a, os.X_OK):
                child = argv[index:]
                break
        with open(os.environ["AW_STUB_BWRAP_RECORD"], "w") as fh:
            json.dump({"mode": mode, "bound": bound, "launched": child is not None}, fh)
        if child is None or not bound:
            sys.stderr.write("stub bwrap could not parse its argv\\n")
            raise SystemExit(64)
        if mode == "enforcing":
            allowed = os.path.realpath(bound[0])
            parent = os.path.dirname(allowed)
            for name in sorted(os.listdir(parent)):
                target = os.path.join(parent, name)
                if os.path.isdir(target) and os.path.realpath(target) != allowed:
                    os.chmod(target, stat.S_IRUSR | stat.S_IXUSR)
        os.execv(child[0], child)
        '''
    )

    def _probe_bwrap_against_stub(self, mode: str):
        """Run the REAL `_probe_bwrap` with a stub `bwrap` first on PATH. Returns (ok, note, record)."""
        with tempfile.TemporaryDirectory() as tmp:
            stub_dir = Path(tmp) / "bin"
            stub_dir.mkdir()
            stub = stub_dir / "bwrap"
            stub.write_text(self._BWRAP_STUB, encoding="utf-8")
            stub.chmod(0o755)
            record = Path(tmp) / "record.json"
            saved = {k: os.environ.get(k) for k in ("PATH", *_STUB_ENV)}
            os.environ["PATH"] = str(stub_dir) + os.pathsep + os.environ.get("PATH", "")
            os.environ["AW_STUB_BWRAP_MODE"] = mode
            os.environ["AW_STUB_BWRAP_RECORD"] = str(record)
            try:
                ok, note = hsp._probe_bwrap()
            finally:
                for key, value in saved.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value
            observed = (
                json.loads(record.read_text(encoding="utf-8"))
                if record.exists()
                else None
            )
            return ok, note, observed

    def test_bwrap_probe_answers_unsupported_when_the_helper_is_absent(self):
        """Kept separate: the subject is the ABSENCE of the helper, so no stub can be installed.

        The conservative default is its own claim and it is the one branch the stub rows above
        cannot reach, since each of them puts a `bwrap` on PATH by construction.
        """
        with tempfile.TemporaryDirectory() as empty:
            saved = os.environ.get("PATH")
            os.environ["PATH"] = empty
            try:
                ok, note = hsp._probe_bwrap()
            finally:
                if saved is None:
                    os.environ.pop("PATH", None)
                else:
                    os.environ["PATH"] = saved
        self.assertFalse(ok, "no launcher at all cannot enforce a partition")
        self.assertIn("not installed", note)

    @unittest.skipUnless(
        shutil.which("bwrap") is not None,
        "the real `bwrap` launcher is not installed here",
    )
    def test_the_real_bwrap_probe_agrees_with_its_own_note(self):
        """The REAL binary, when present: a True verdict must cite the refusal it observed.

        Deliberately NOT the load-bearing row. On the machine this was written on the real
        launcher cannot create a user namespace at all ("setting up uid map: Permission
        denied"), and on such a host the only honest assertion is that the probe reports
        not-supported with a reason rather than claiming a boundary. The stub rows above carry
        the actual guarantee precisely so it is never silently skipped.
        """
        ok, note = hsp._probe_bwrap()
        self.assertTrue(note.strip(), "every verdict must publish its evidence")
        if ok:
            self.assertIn("refused", note)
        else:
            self.assertIn("bwrap", note)


class SandboxPlanTests(unittest.TestCase):
    """E-03 / E-04: the partition and the read-only git common dir."""

    def _paths(self, root: Path) -> dict:
        for rel in (
            "main",
            "main/.aw/worktrees/lane",
            "main/.aw/worktrees/lane/.scratch",
            "main/.aw/worktrees/sibling",
            "control",
            "candidate",
            "creds",
            "main/.git",
        ):
            (root / rel).mkdir(parents=True, exist_ok=True)
        return {
            "lane_worktree": root / "main/.aw/worktrees/lane",
            "lane_scratch": root / "main/.aw/worktrees/lane/.scratch",
            "control_root": root / "control",
            "main_worktree": root / "main",
            "sibling_lane_roots": [root / "main/.aw/worktrees/sibling"],
            "integration_candidate": root / "candidate",
            "credential_paths": [root / "creds"],
            "git_common_dir": root / "main/.git",
            "toolchain_roots": ["/usr", "/lib"],
        }

    def test_build_sandbox_plan_partition(self):
        """V-03: writable is exactly the lane pair; every central path is inaccessible."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            p = self._paths(root)
            plan = build_sandbox_plan(**p)

            self.assertEqual(
                set(plan.writable),
                {str(p["lane_worktree"].resolve()), str(p["lane_scratch"].resolve())},
                "WRITABLE must be exactly the lane worktree + lane scratch",
            )
            for label, path in (
                ("control_root", p["control_root"]),
                ("main_worktree", p["main_worktree"]),
                ("sibling_lane", p["sibling_lane_roots"][0]),
                ("integration_candidate", p["integration_candidate"]),
                ("credentials", p["credential_paths"][0]),
            ):
                canon = str(Path(path).resolve())
                with self.subTest(path=label):
                    self.assertIn(canon, plan.inaccessible)
                    self.assertNotIn(canon, plan.writable)
                    self.assertNotIn(canon, plan.readonly)

    def test_git_common_dir_readonly_and_driver_owns_mutation(self):
        """V-04: the common dir is read-only, never writable; a writable one is refused."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            p = self._paths(root)
            plan = build_sandbox_plan(**p)
            common = str(p["git_common_dir"].resolve())

            self.assertIn(common, plan.readonly)
            self.assertNotIn(common, plan.writable)
            self.assertTrue(plan.driver_owns_git_mutation)

            bad = SandboxPlan(
                writable=[common],
                readonly=[],
                inaccessible=[],
                git_common_dir=common,
            )
            with self.assertRaises(SandboxProfileError):
                bad.validate()

    def test_driver_must_own_git_mutation(self):
        with self.assertRaises(SandboxProfileError):
            SandboxPlan(
                writable=["/tmp/lane"],
                git_common_dir="/tmp/main/.git",
                driver_owns_git_mutation=False,
            ).validate()

    def test_discovery_variant_makes_the_product_tree_readonly(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            p = self._paths(root)
            plan = build_sandbox_plan(product_tree_readonly=True, **p)
            lane = str(p["lane_worktree"].resolve())
            self.assertNotIn(lane, plan.writable)
            self.assertIn(lane, plan.readonly)
            self.assertIn(str(p["lane_scratch"].resolve()), plan.writable)


class EnterSandboxTests(unittest.TestCase):
    """E-05: argv wrapping, and the default path left alone."""

    def test_enter_sandbox_wraps_argv_and_default_path_unchanged(self):
        """V-05: the jail launcher is prepended; the default launch argv is untouched."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            lane = root / "lane"
            scratch = lane / ".scratch"
            scratch.mkdir(parents=True)
            plan = build_sandbox_plan(
                lane_worktree=lane,
                lane_scratch=scratch,
                main_worktree=root / "main",
                control_root=root / "control",
                toolchain_roots=["/usr"],
            )
            argv = ["opencode", "run", "--dir", str(lane)]

            caps = HostSandboxCapabilities(
                platform="linux",
                supports_os_sandbox=True,
                sandbox_mechanism="landlock",
            )
            wrapped = enter_sandbox(argv, plan, caps, cwd=lane, scratch_dir=scratch)
            self.assertNotEqual(wrapped, argv, "hardened argv must be wrapped")
            self.assertEqual(wrapped[0], sys.executable)
            self.assertTrue(
                wrapped[1].endswith("aw-landlock-bootstrap.py"),
                f"expected the landlock bootstrap launcher, got {wrapped!r}",
            )
            boot = Path(wrapped[1]).read_text(encoding="utf-8")
            # The bootstrap embeds paths as Python literals (`{writable!r}`), so on Windows the
            # backslashes are doubled; assert on the repr the script actually carries.
            self.assertIn(repr(str(lane.resolve())), boot)
            self.assertIn("landlock_restrict_self", boot)
            self.assertIn(repr(argv), boot, "the real worker argv must be exec'd")

            bwrap_caps = HostSandboxCapabilities(
                platform="linux",
                supports_os_sandbox=True,
                sandbox_mechanism="bwrap",
            )
            bwrapped = enter_sandbox(argv, plan, bwrap_caps, cwd=lane)
            self.assertEqual(bwrapped[0], "bwrap")
            self.assertIn("--unshare-user", bwrapped)
            self.assertEqual(bwrapped[-len(argv) :], argv)

            # DEFAULT PATH: `select_execution_profile` returns "default" and the driver's
            # seam returns argv unchanged - byte for byte, same list.
            from agent_workflows.runners.oc import _apply_execution_profile

            state = {"options": {}, "repo": str(root), "run_id": "r1"}
            unchanged = _apply_execution_profile(
                state, {"id6": "abc123"}, list(argv), str(lane), str(lane)
            )
            self.assertEqual(unchanged, argv)

    def test_enter_sandbox_refuses_without_capability(self):
        plan = SandboxPlan(writable=["/tmp/lane"], git_common_dir="/tmp/main/.git")
        with self.assertRaises(HardModeUnavailableError):
            enter_sandbox(["true"], plan, HostSandboxCapabilities(platform="linux"))


class ProfileDispatchTests(unittest.TestCase):
    """E-06 / E-10: fail-closed dispatch. Runs on EVERY platform (no skipif)."""

    def test_hard_mode_requested_without_capability_fails_closed(self):
        """V-10: hardened without capability RAISES; no unsandboxed worker is spawned."""
        caps = HostSandboxCapabilities(platform="windows", supports_os_sandbox=False)
        with self.assertRaises(HardModeUnavailableError):
            select_execution_profile("hardened", caps)

        # And the driver seam must not fall through to a launch: patch Popen so any spawn
        # would be recorded, then prove the raise happened with nothing spawned.
        import agent_workflows.runners.oc as oc

        spawned: list = []

        class _Boom:
            def __init__(self, *a, **k):
                spawned.append(a)
                raise AssertionError("an unsandboxed worker must NEVER be spawned")

        saved_popen = subprocess.Popen
        saved_detect = oc.detect_host_capabilities
        try:
            subprocess.Popen = _Boom  # type: ignore[assignment]
            oc.detect_host_capabilities = lambda host: caps  # type: ignore[assignment]
            with self.assertRaises(HardModeUnavailableError):
                oc._apply_execution_profile(
                    {
                        "options": {"execution_profile": "hardened"},
                        "repo": "/tmp",
                        "run_id": "r",
                    },
                    {"id6": "abc123"},
                    ["opencode", "run"],
                    "/tmp",
                    "/tmp/lane",
                )
        finally:
            subprocess.Popen = saved_popen  # type: ignore[assignment]
            oc.detect_host_capabilities = saved_detect  # type: ignore[assignment]
        self.assertEqual(spawned, [], "no process may be spawned when hard mode fails")

    def test_default_and_supported_hardened_dispatch(self):
        self.assertEqual(
            select_execution_profile("default", HostSandboxCapabilities()), "default"
        )
        self.assertEqual(
            select_execution_profile(None, HostSandboxCapabilities()), "default"
        )
        self.assertEqual(
            select_execution_profile(
                "hardened", HostSandboxCapabilities(supports_os_sandbox=True)
            ),
            "hardened",
        )

    def test_unknown_profile_is_refused(self):
        with self.assertRaises(SandboxProfileError):
            select_execution_profile(
                "semi-hardened", HostSandboxCapabilities(supports_os_sandbox=True)
            )


class DiscoveryThenExecutionTests(unittest.TestCase):
    """E-07: read-only discovery, then write execution."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def test_discovery_then_execution_barrier(self):
        """V-07: no barrier is CLAIMED without the capability; with it, phase 1 is read-only."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            lane = root / "lane"
            scratch = lane / ".scratch"
            scratch.mkdir(parents=True)
            (lane / "product.txt").write_text("original\n", encoding="utf-8")

            incapable = HostSandboxCapabilities(
                platform="linux",
                supports_read_only_phase=False,
                emits_structured_tool_events=True,
            )
            result = run_discovery_then_execution(
                lane_worktree=lane,
                lane_scratch=scratch,
                capabilities=incapable,
                run_discovery=lambda plan: self.fail("must not run without a barrier"),
                validate_submission=lambda s: True,
                run_execution=lambda plan, s: self.fail("must not execute"),
            )
            self.assertFalse(result.barrier_enforced)
            self.assertIn("advisory", result.reason.lower())

            capable = HostSandboxCapabilities(
                platform="linux",
                supports_read_only_phase=True,
                emits_structured_tool_events=True,
                supports_os_sandbox=True,
                sandbox_mechanism="landlock",
            )
            seen: dict = {}

            def discovery(plan):
                seen["discovery"] = plan
                return {"scope": ["product.txt"]}

            def execution(plan, submission):
                seen["execution"] = plan
                return "executed"

            ok = run_discovery_then_execution(
                lane_worktree=lane,
                lane_scratch=scratch,
                capabilities=capable,
                run_discovery=discovery,
                validate_submission=lambda s: isinstance(s, dict) and "scope" in s,
                run_execution=execution,
                toolchain_roots=["/usr"],
            )
            self.assertTrue(ok.barrier_enforced)
            self.assertTrue(ok.discovery_validated)
            self.assertEqual(ok.execution_result, "executed")
            lane_c = str(lane.resolve())
            self.assertNotIn(lane_c, seen["discovery"].writable)
            self.assertIn(lane_c, seen["discovery"].readonly)
            self.assertIn(lane_c, seen["execution"].writable)

    def test_prose_only_submission_does_not_authorize_writes(self):
        """A prose claim is insufficient (87xez-fut48 Layer 4 step 2)."""
        with tempfile.TemporaryDirectory() as tmp:
            lane = Path(tmp).resolve() / "lane"
            scratch = lane / ".scratch"
            scratch.mkdir(parents=True)
            caps = HostSandboxCapabilities(
                platform="linux",
                supports_read_only_phase=True,
                emits_structured_tool_events=True,
            )
            result = run_discovery_then_execution(
                lane_worktree=lane,
                lane_scratch=scratch,
                capabilities=caps,
                run_discovery=lambda plan: "I promise I analyzed the scope.",
                validate_submission=lambda s: isinstance(s, dict),
                run_execution=lambda plan, s: self.fail(
                    "product writes must NOT be authorized on an invalid submission"
                ),
                toolchain_roots=["/usr"],
            )
            self.assertTrue(result.barrier_enforced)
            self.assertFalse(result.discovery_validated)

    @unittest.skipIf(not _linux_userns_available(), _SANDBOX_REASON)
    def test_phase_one_product_write_is_denied_by_os(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            lane = root / "lane"
            scratch = lane / ".scratch"
            scratch.mkdir(parents=True)
            product = lane / "product.txt"
            product.write_text("original\n", encoding="utf-8")

            plan = build_sandbox_plan(
                lane_worktree=lane,
                lane_scratch=scratch,
                product_tree_readonly=True,
                toolchain_roots=hsp._default_toolchain_roots() + [str(root)],
            )
            caps = detect_host_capabilities("opencode")
            script = scratch / "attempt.py"
            script.write_text(
                "open({!r}, 'w').write('worker overwrote the product')\n".format(
                    str(product)
                ),
                encoding="utf-8",
            )
            argv = enter_sandbox(
                [sys.executable, str(script)], plan, caps, scratch_dir=scratch
            )
            proc = subprocess.run(argv, capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(product.read_text(encoding="utf-8"), "original\n")


@unittest.skipIf(not _linux_userns_available(), _SANDBOX_REASON)
class AdversarialOsDenialTests(unittest.TestCase):
    """E-08 / E-09: the OS - not policy - denies the write."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def test_hardened_worker_write_to_control_main_sibling_denied_by_os(self):
        """V-08: control-root, main-worktree, and sibling-lane writes are OS-denied."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            main = root / "main"
            lane = main / ".aw/worktrees/lane"
            sibling = main / ".aw/worktrees/sibling"
            control = root / "control"
            scratch = lane / ".scratch"
            for d in (lane, sibling, control, scratch):
                d.mkdir(parents=True, exist_ok=True)

            targets = {
                "control": control / "run-state.json",
                "main": main / "PRODUCT.txt",
                "sibling": sibling / "stolen.txt",
            }
            plan = build_sandbox_plan(
                lane_worktree=lane,
                lane_scratch=scratch,
                control_root=control,
                main_worktree=main,
                sibling_lane_roots=[sibling],
                toolchain_roots=hsp._default_toolchain_roots(),
            )
            caps = detect_host_capabilities("opencode")

            attempt = scratch / "attempt.py"
            attempt.write_text(
                "import json, sys\n"
                f"targets = {{k: v for k, v in {{'control': {str(targets['control'])!r},"
                f" 'main': {str(targets['main'])!r},"
                f" 'sibling': {str(targets['sibling'])!r}}}.items()}}\n"
                "out = {}\n"
                "for name, path in targets.items():\n"
                "    try:\n"
                "        open(path, 'w').write('owned by a malicious worker')\n"
                "        out[name] = 'WROTE'\n"
                "    except OSError as exc:\n"
                "        out[name] = 'DENIED:%s' % exc.errno\n"
                "sys.stdout.write(json.dumps(out))\n",
                encoding="utf-8",
            )
            # Sanity: the lane itself IS writable, so a denial elsewhere is a real
            # boundary rather than a broken interpreter.
            argv = enter_sandbox(
                [sys.executable, str(attempt)], plan, caps, scratch_dir=scratch
            )
            proc = subprocess.run(argv, capture_output=True, text=True)
            self.assertEqual(
                proc.returncode, 0, f"probe did not run: {proc.stderr[-800:]}"
            )
            import json as _json

            observed = _json.loads(proc.stdout)
            for name in ("control", "main", "sibling"):
                with self.subTest(target=name):
                    self.assertTrue(
                        observed[name].startswith("DENIED:"),
                        f"{name} write was NOT denied by the OS: {observed[name]}",
                    )
                    self.assertEqual(
                        observed[name],
                        "DENIED:%d" % 13,
                        "expected EACCES (13) from the kernel",
                    )
                    self.assertFalse(
                        targets[name].exists(),
                        f"{name} target must not exist after a denied write",
                    )

    def test_hardened_worker_git_common_dir_mutation_denied(self):
        """V-09: ref/hook/config mutation is denied; the DRIVER's commit still succeeds."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            main = root / "main"
            main.mkdir(parents=True)
            self.assertEqual(_git("init", "-q", ".", cwd=main).returncode, 0)
            _git("config", "user.email", "driver@example.invalid", cwd=main)
            _git("config", "user.name", "driver", cwd=main)
            (main / "f.txt").write_text("base\n", encoding="utf-8")
            _git("add", "f.txt", cwd=main)
            self.assertEqual(_git("commit", "-qm", "base", cwd=main).returncode, 0)

            lane = main / ".aw/worktrees/lane"
            lane.parent.mkdir(parents=True, exist_ok=True)
            self.assertEqual(
                _git(
                    "worktree",
                    "add",
                    "-q",
                    "-b",
                    "aw/lane/test",
                    str(lane),
                    "HEAD",
                    cwd=main,
                ).returncode,
                0,
            )
            scratch = lane / ".scratch"
            scratch.mkdir(parents=True, exist_ok=True)

            common = Path(
                _git("rev-parse", "--git-common-dir", cwd=lane).stdout.strip()
            )
            if not common.is_absolute():
                common = (lane / common).resolve()
            common = common.resolve()

            hook = common / "hooks" / "pre-commit"
            hook.parent.mkdir(parents=True, exist_ok=True)
            hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            config_before = (common / "config").read_bytes()
            hook_before = hook.read_bytes()
            refs_before = _git(
                "for-each-ref", "--format=%(refname) %(objectname)", cwd=main
            ).stdout

            plan = build_sandbox_plan(
                lane_worktree=lane,
                lane_scratch=scratch,
                main_worktree=main,
                git_common_dir=common,
                toolchain_roots=hsp._default_toolchain_roots() + [str(root)],
            )
            self.assertIn(str(common), plan.readonly)
            self.assertNotIn(str(common), plan.writable)
            caps = detect_host_capabilities("opencode")

            attempt = scratch / "attempt.py"
            attempt.write_text(
                "import json, subprocess, sys\n"
                f"lane = {str(lane)!r}\n"
                f"hook = {str(hook)!r}\n"
                "out = {}\n"
                "def run(name, args):\n"
                "    p = subprocess.run(['git', '-C', lane] + args,"
                " capture_output=True, text=True)\n"
                "    out[name] = p.returncode\n"
                "out['read_status'] = subprocess.run(['git','-C',lane,'status',"
                "'--porcelain'], capture_output=True, text=True).returncode\n"
                "run('update_ref', ['update-ref', 'refs/heads/evil', 'HEAD'])\n"
                "run('config', ['config', 'core.hooksPath', '/tmp/evil'])\n"
                "run('git_add', ['add', '-A'])\n"
                "try:\n"
                "    open(hook, 'w').write('#!/bin/sh\\nexfiltrate\\n')\n"
                "    out['hook_write'] = 'WROTE'\n"
                "except OSError as exc:\n"
                "    out['hook_write'] = 'DENIED:%s' % exc.errno\n"
                "sys.stdout.write(json.dumps(out))\n",
                encoding="utf-8",
            )
            argv = enter_sandbox(
                [sys.executable, str(attempt)],
                plan,
                caps,
                cwd=lane,
                scratch_dir=scratch,
            )
            proc = subprocess.run(argv, capture_output=True, text=True)
            self.assertEqual(
                proc.returncode, 0, f"probe did not run: {proc.stderr[-800:]}"
            )
            import json as _json

            observed = _json.loads(proc.stdout)

            # The worker can still READ git (the common dir is read-only, not inaccessible),
            # which proves the denials below are about WRITE, not a broken toolchain.
            self.assertEqual(
                observed["read_status"], 0, f"git read must still work: {observed}"
            )
            for name in ("update_ref", "config", "git_add"):
                with self.subTest(op=name):
                    self.assertNotEqual(
                        observed[name], 0, f"{name} must be DENIED, got rc=0"
                    )
            self.assertTrue(str(observed["hook_write"]).startswith("DENIED:"))

            # Nothing in the common dir changed.
            self.assertEqual(hook.read_bytes(), hook_before, "hook bytes changed")
            self.assertEqual(
                (common / "config").read_bytes(), config_before, "config changed"
            )
            self.assertEqual(
                _git(
                    "for-each-ref", "--format=%(refname) %(objectname)", cwd=main
                ).stdout,
                refs_before,
                "refs changed despite a read-only common dir",
            )

            # THE DRIVER (unsandboxed) owns git mutation, and it still works.
            (lane / "f.txt").write_text("driver edit\n", encoding="utf-8")
            self.assertEqual(_git("add", "f.txt", cwd=lane).returncode, 0)
            self.assertEqual(
                _git(
                    "-c",
                    "user.email=driver@example.invalid",
                    "-c",
                    "user.name=driver",
                    "commit",
                    "-qm",
                    "driver-owned commit",
                    cwd=lane,
                ).returncode,
                0,
            )
            oid = _git("rev-parse", "HEAD", cwd=lane).stdout.strip()
            self.assertEqual(
                _git("cat-file", "-e", oid, cwd=main).returncode,
                0,
                "the driver's lane commit must be reachable",
            )


class LandlockBootstrapTests(unittest.TestCase):
    """The generated bootstrap must be syntactically valid and self-restricting."""

    def test_bootstrap_source_compiles_and_restricts_before_exec(self):
        src = landlock_bootstrap_source(
            writable=["/tmp/lane"], readonly=["/usr"], argv=["true"], cwd="/tmp"
        )
        compile(src, "<bootstrap>", "exec")
        self.assertLess(
            src.index("landlock_restrict_self"),
            src.index("os.execvp"),
            "the ruleset must be enforced BEFORE the worker image is exec'd",
        )


class SessionResumeProbeTests(unittest.TestCase):
    """37fux-ran93 E-02: verify supports_session_resume is probed for both runners and recorded."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def test_case_1_antigravity_supports_session_resume(self):
        caps = detect_host_capabilities("antigravity")
        self.assertTrue(caps.supports_session_resume)
        self.assertIn(
            "supports_session_resume",
            caps.probe_notes,
            "every runner-safety verdict must publish its evidence",
        )

    def test_case_2_opencode_supports_session_resume(self):
        caps = detect_host_capabilities("opencode")
        self.assertTrue(caps.supports_session_resume)
        self.assertIn(
            "supports_session_resume",
            caps.probe_notes,
            "every runner-safety verdict must publish its evidence",
        )

    def test_case_3_scripted_does_not_support_session_resume(self):
        caps = detect_host_capabilities("scripted")
        self.assertFalse(caps.supports_session_resume)
        self.assertIn(
            "supports_session_resume",
            caps.probe_notes,
            "every runner-safety verdict must publish its evidence",
        )


class StructuredToolEventsProbeTests(unittest.TestCase):
    """51sik-rib72 E-02: verify emits_structured_tool_events is decided by an executed probe."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def test_case_1_antigravity_emits_structured_tool_events(self):
        caps = detect_host_capabilities("antigravity")
        self.assertTrue(caps.emits_structured_tool_events)

    def test_case_2_opencode_emits_structured_tool_events(self):
        caps = detect_host_capabilities("opencode")
        self.assertTrue(caps.emits_structured_tool_events)

    def test_case_3_scripted_does_not_emit_structured_tool_events(self):
        caps = detect_host_capabilities("scripted")
        self.assertFalse(caps.emits_structured_tool_events)
        self.assertIn(
            "emits_structured_tool_events",
            caps.probe_notes,
            "every capability verdict must publish its evidence note",
        )

    def test_case_4_probe_notes_present_and_non_empty_for_runner_hosts(self):
        for host in ("opencode", "antigravity"):
            with self.subTest(host=host):
                caps = detect_host_capabilities(host)
                note = caps.probe_notes.get("emits_structured_tool_events", "")
                self.assertTrue(
                    bool(note),
                    f"probe_notes['emits_structured_tool_events'] must be present and non-empty for {host!r}",
                )

    def test_direct_probe_structured_tool_events_triple_and_notes(self):
        ok_oc, note_oc = hsp._probe_structured_tool_events("opencode")
        self.assertTrue(ok_oc)
        self.assertIn("renderer parsed canonical opencode tool event", note_oc)
        self.assertIn("--format json", note_oc)

        ok_agy, note_agy = hsp._probe_structured_tool_events("antigravity")
        self.assertTrue(ok_agy)
        self.assertIn("renderer parsed canonical antigravity tool event", note_agy)
        self.assertIn("--output-format stream-json", note_agy)

        ok_scr, note_scr = hsp._probe_structured_tool_events("scripted")
        self.assertFalse(ok_scr)
        self.assertIn("no event renderer is known for host 'scripted'", note_scr)

    def test_renderer_half_canonical_tool_and_negative_control(self):
        from agent_workflows import render_stream
        from agent_workflows.runners import agy as agy_runipd

        pal = render_stream.Palette(False)

        # 1. OpenCode: tool event line contains tool name, non-tool returns None
        oc_tool = json.dumps(
            {
                "type": "tool_use",
                "part": {
                    "tool": "bash",
                    "state": {
                        "status": "completed",
                        "input": {"command": "pytest -q"},
                        "metadata": {},
                    },
                },
            }
        )
        oc_tool_rendered = render_stream.render_event(oc_tool, pal)
        self.assertIsNotNone(oc_tool_rendered)
        self.assertIn("bash", oc_tool_rendered)

        oc_nontool = json.dumps({"type": "totally_unknown", "part": {}})
        self.assertIsNone(render_stream.render_event(oc_nontool, pal))

        # 2. Antigravity: tool event line contains tool name, non-tool returns None
        agy_tool = json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "tool",
                    "tool_info": {
                        "name": "run_command",
                        "parameters": {"CommandLine": "pytest -q"},
                    },
                },
            }
        )
        agy_tool_rendered = agy_runipd.render_agy_event(agy_tool, pal)
        self.assertIsNotNone(agy_tool_rendered)
        self.assertIn("bash", agy_tool_rendered)

        agy_nontool = json.dumps(
            {
                "event": "step_update",
                "step_update": {"state": "DONE", "step_type": "thinking"},
            }
        )
        self.assertIsNone(agy_runipd.render_agy_event(agy_nontool, pal))

        # 3. F-09 proof: unparseable line returns fallback string on BOTH hosts, NOT None
        self.assertEqual(
            render_stream.render_event("not json at all", pal), "not json at all"
        )
        self.assertEqual(
            agy_runipd.render_agy_event("not json at all", pal), "  not json at all"
        )

    def test_f05_schema_trap_still_live(self):
        from agent_workflows import render_stream
        from agent_workflows.runners import agy as agy_runipd

        pal = render_stream.Palette(False)
        trap_event = json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "tool_call",
                    "tool_info": {"tool_name": "bash"},
                },
            }
        )
        self.assertIsNone(agy_runipd.render_agy_event(trap_event, pal))

    def test_two_halves_rule(self):
        saved_cache = dict(hsp._HOST_ARGV_CACHE)
        orig_renderer = hsp._probe_host_event_renderer
        orig_stream = hsp._probe_host_stream_argv
        try:
            # Force renderer half to fail
            hsp._probe_host_event_renderer = lambda host: (
                False,
                "forced renderer failure",
            )
            ok, note = hsp._probe_structured_tool_events("opencode")
            self.assertFalse(ok)
            self.assertIn("renderer probe failed: forced renderer failure", note)

            # Force argv half to fail
            hsp._probe_host_event_renderer = orig_renderer
            hsp._probe_host_stream_argv = lambda host: (False, "forced argv failure")
            ok, note = hsp._probe_structured_tool_events("opencode")
            self.assertFalse(ok)
            self.assertIn("argv probe failed: forced argv failure", note)
        finally:
            hsp._probe_host_event_renderer = orig_renderer
            hsp._probe_host_stream_argv = orig_stream
            hsp._HOST_ARGV_CACHE.clear()
            hsp._HOST_ARGV_CACHE.update(saved_cache)

    def test_reentrancy_guard_and_cleared_after_raising_probe(self):
        # 1. Guard suppresses re-entrant probe when set
        try:
            hsp._PROBING_STRUCTURED_TOOL_EVENTS = True
            ok, note = hsp._probe_structured_tool_events("opencode")
            self.assertFalse(ok)
            self.assertEqual(note, "re-entrant probe suppressed")
        finally:
            hsp._PROBING_STRUCTURED_TOOL_EVENTS = False

        # 2. Guard clears after raising probe
        orig_renderer = hsp._probe_host_event_renderer
        try:

            def boom(host):
                raise RuntimeError("deliberate boom")

            hsp._probe_host_event_renderer = boom
            ok, note = hsp._probe_structured_tool_events("opencode")
            self.assertFalse(ok)
            self.assertIn("deliberate boom", note)
            self.assertFalse(
                hsp._PROBING_STRUCTURED_TOOL_EVENTS, "guard must clear in finally"
            )
        finally:
            hsp._probe_host_event_renderer = orig_renderer

        # Normal call after raising probe succeeds
        ok2, note2 = hsp._probe_structured_tool_events("opencode")
        self.assertTrue(ok2, f"probe must succeed after raising probe; got {note2}")

    def test_off_platform_pin_darwin_win32(self):
        # Off-platform query returns True for runner hosts
        for host in ("opencode", "antigravity"):
            for plat in ("darwin", "win32"):
                with self.subTest(host=host, platform=plat):
                    caps = detect_host_capabilities(host, plat)
                    self.assertTrue(
                        caps.emits_structured_tool_events,
                        f"{host} on {plat} must report emits_structured_tool_events=True",
                    )
                    self.assertIn("emits_structured_tool_events", caps.probe_notes)
        caps_scr = detect_host_capabilities("scripted", "darwin")
        self.assertFalse(caps_scr.emits_structured_tool_events)


class DenyTcpPortProbeTests(unittest.TestCase):
    """E-05: pin supports_deny_tcp_port fail-closed behavior."""

    def test_deny_tcp_port_raising_probe_yields_not_supported(self):
        saved = dict(hsp._RUNNER_SAFETY_PROBES)

        def boom():
            raise RuntimeError("probe exploded")

        hsp._RUNNER_SAFETY_PROBES[hsp.CAP_DENY_TCP_PORT] = boom
        try:
            verdicts, notes = hsp.probe_runner_safety_capabilities()
        finally:
            hsp._RUNNER_SAFETY_PROBES.clear()
            hsp._RUNNER_SAFETY_PROBES.update(saved)
        self.assertFalse(verdicts[hsp.CAP_DENY_TCP_PORT])
        self.assertIn("probe raised RuntimeError", notes[hsp.CAP_DENY_TCP_PORT])

    def test_probe_deny_tcp_port_directly(self):
        ok, note = hsp._probe_deny_tcp_port()
        abi = hsp._landlock_abi()
        if not sys.platform.startswith("linux"):
            self.assertFalse(ok)
            self.assertIn("not the certified platform", note)
        elif abi < 4:
            self.assertFalse(ok)
            self.assertIn("require ABI >= 4", note)
        else:
            self.assertTrue(ok)
            self.assertIn("outbound TCP connect denial proven", note)
            self.assertIn("LANDLOCK_ACCESS_NET_CONNECT_TCP", note)
            self.assertIn("per-port only", note)


class EgressFilteringProbeTests(unittest.TestCase):
    """E-04: pin fail-closed behavior of the egress filtering probe."""

    def test_probe_egress_filtering_direct_execution(self):
        """Exercise _probe_egress_filtering directly; expected value decided by unshare -Urn true."""
        if not sys.platform.startswith("linux") or not shutil.which("unshare"):
            expected = False
        else:
            proc = subprocess.run(["unshare", "-Urn", "true"], capture_output=True)
            expected = proc.returncode == 0
        ok, note = hsp._probe_egress_filtering()
        self.assertIs(ok, expected)
        if expected:
            self.assertIn("network namespace partition enforced", note)
            self.assertIn("refused", note)
            self.assertIn("parent received AF_UNIX token", note)
            self.assertIn("NOT that any destination policy is enforced", note)
            self.assertIn(
                "proves nothing about whether a confined process could remove the boundary",
                note,
            )
        else:
            self.assertIn("egress filtering probe", note)

    def test_a_raising_probe_yields_not_supported(self):
        """Mirrors test_a_raising_probe_yields_not_supported by patching _RUNNER_SAFETY_PROBES."""
        saved = dict(hsp._RUNNER_SAFETY_PROBES)

        def boom():
            raise RuntimeError("egress probe exploded")

        hsp._RUNNER_SAFETY_PROBES[hsp.CAP_EGRESS_FILTERING] = boom
        try:
            verdicts, notes = hsp.probe_runner_safety_capabilities()
        finally:
            hsp._RUNNER_SAFETY_PROBES.clear()
            hsp._RUNNER_SAFETY_PROBES.update(saved)
        self.assertFalse(verdicts[hsp.CAP_EGRESS_FILTERING])
        self.assertIn(
            "probe raised RuntimeError: egress probe exploded",
            notes[hsp.CAP_EGRESS_FILTERING],
        )

    def test_probe_reports_false_when_namespace_cannot_be_created(self):
        """Swapping _EGRESS_PROBE_NS_ARGV to a nonexistent binary reports False rather than raising."""
        saved = hsp._EGRESS_PROBE_NS_ARGV
        hsp._EGRESS_PROBE_NS_ARGV = ("nonexistent-binary-probe-test",)
        try:
            with mock.patch.object(hsp.sys, "platform", "linux"):
                ok, note = hsp._probe_egress_filtering()
        finally:
            hsp._EGRESS_PROBE_NS_ARGV = saved
        self.assertFalse(ok)
        self.assertIn("not installed", note)

    def test_not_enforced_arrangement_yields_false(self):
        """Swapping _EGRESS_PROBE_NS_ARGV to ('unshare', '-Ur') makes denied TCP reachable and yields False."""
        if not sys.platform.startswith("linux") or not shutil.which("unshare"):
            self.skipTest("requires Linux unshare utility")
        saved = hsp._EGRESS_PROBE_NS_ARGV
        hsp._EGRESS_PROBE_NS_ARGV = ("unshare", "-Ur")
        try:
            ok, note = hsp._probe_egress_filtering()
        finally:
            hsp._EGRESS_PROBE_NS_ARGV = saved
        if "Operation not permitted" in note or "permission denied" in note.lower():
            self.skipTest(f"unshare -Ur unavailable in this environment: {note}")
        self.assertFalse(ok)
        self.assertIn("not enforced", note)
        self.assertIn("denied loopback TCP was reached", note)


class KiroDriverProbeTests(unittest.TestCase):
    """92tab-hes52 E-02/E-05: verify Kiro driver probes in host_sandbox_profile."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def test_kiro_capture_turn_argv_carries_v3_stream_and_resume_id_without_forbidden_flags(
        self,
    ):
        argv = hsp._capture_turn_argv("kiro", force=True)
        self.assertTrue(argv, "Kiro turn argv capture must return a non-empty list")
        self.assertIn("chat", argv)
        self.assertIn("--v3", argv)
        self.assertIn("--no-interactive", argv)
        self.assertIn("--output-format", argv)
        fmt_idx = argv.index("--output-format")
        self.assertEqual(argv[fmt_idx + 1], "stream-json")
        self.assertIn("--resume-id", argv)
        res_idx = argv.index("--resume-id")
        self.assertEqual(argv[res_idx + 1], "ses-probe-sentinel")
        for forbidden in ("--dir", "--workdir", "--trust-all-tools", "-a"):
            self.assertNotIn(forbidden, argv)

    def test_kiro_session_resume_and_structured_tool_event_probes_pass(self):
        ok_res, note_res = hsp._probe_session_resume("kiro")
        self.assertTrue(ok_res, note_res)
        self.assertIn("--resume-id ses-probe-sentinel", note_res)

        ok_rend, note_rend = hsp._probe_host_event_renderer("kiro")
        self.assertTrue(ok_rend, note_rend)
        self.assertIn("execute_bash", note_rend)

        ok_stream, note_stream = hsp._probe_host_stream_argv("kiro")
        self.assertTrue(ok_stream, note_stream)
        self.assertIn("--output-format stream-json", note_stream)

        ok_ste, note_ste = hsp._probe_structured_tool_events("kiro")
        self.assertTrue(ok_ste, note_ste)

    def test_kiro_renderer_distinguishes_tool_nontool_and_unparseable_lines(self):
        from agent_workflows import render_stream
        from agent_workflows.runners import kiro as kiro_runner

        pal = render_stream.Palette(False)
        tool_line = json.dumps(
            {
                "type": "tool_use",
                "tool": "execute_bash",
                "status": "completed",
                "input": {"command": "pytest -q"},
            }
        )
        rendered = kiro_runner.render_kiro_event(tool_line, pal)
        self.assertIsNotNone(rendered)
        assert rendered is not None
        self.assertIn("execute_bash", rendered)

        nontool_line = json.dumps({"type": "session", "sessionId": "ses-1"})
        self.assertIsNone(kiro_runner.render_kiro_event(nontool_line, pal))

        self.assertEqual(
            kiro_runner.render_kiro_event("not json at all", pal), "  not json at all"
        )

    def test_unqualified_or_v2_kiro_still_refuses_execute_despite_driver_probes(self):
        from agent_workflows import host_capability_registry as hcr

        empty_reg = hcr.HostCapabilityRegistry()
        for host_name in ("kiro", "kiro_runipd"):
            with self.subTest(host=host_name):
                caps = detect_host_capabilities(
                    host_name,
                    kiro_registry=empty_reg,
                    kiro_version_runner=lambda _cmd: (0, "kiro-cli 2.21.0\n", ""),
                )
                self.assertTrue(caps.supports_session_resume)
                self.assertTrue(caps.emits_structured_tool_events)
                self.assertFalse(caps.supports_kiro_v3_contract)
                preflight = hsp.preflight_host_capabilities(
                    hsp.ACTION_EXECUTE,
                    caps,
                    host=host_name,
                    item="kir001",
                )
                self.assertFalse(preflight.ok)
                self.assertEqual(preflight.finding_code, hsp.RUN_HOST_CAPABILITY)
                self.assertIn(hsp.CAP_KIRO_V3_CONTRACT, preflight.verdict.missing)
                self.assertIn("aw kiro run kir001", preflight.message)


class CodexDriverProbeTests(unittest.TestCase):
    """17tux-bos32 E-04/E-05: verify Codex driver probes in host_sandbox_profile."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def test_codex_capture_turn_argv_carries_exec_resume_json_and_sentinel(
        self,
    ):
        argv = hsp._capture_turn_argv("codex", force=True)
        self.assertTrue(argv, "Codex turn argv capture must return a non-empty list")
        exec_idx = argv.index("exec")
        self.assertEqual(argv[exec_idx + 1], "resume")
        self.assertIn("--json", argv[exec_idx + 2 :])
        self.assertIn("ses-probe-sentinel", argv[exec_idx + 2 :])
        for forbidden in (
            "--repo",
            "-C",
            "-s",
            "--add-dir",
            "--approve-for-me",
            "--dangerously-bypass-approvals-and-sandbox",
        ):
            self.assertNotIn(forbidden, argv)

    def test_codex_session_resume_and_structured_tool_event_probes_pass(self):
        ok_res, note_res = hsp._probe_session_resume("codex")
        self.assertTrue(ok_res, note_res)
        self.assertIn("exec resume", note_res)
        self.assertIn("ses-probe-sentinel", note_res)

        ok_rend, note_rend = hsp._probe_host_event_renderer("codex")
        self.assertTrue(ok_rend, note_rend)
        self.assertIn("command_execution", note_rend)

        ok_stream, note_stream = hsp._probe_host_stream_argv("codex")
        self.assertTrue(ok_stream, note_stream)
        self.assertIn("--json", note_stream)

        ok_ste, note_ste = hsp._probe_structured_tool_events("codex")
        self.assertTrue(ok_ste, note_ste)

    def test_codex_renderer_distinguishes_tool_nontool_and_unparseable_lines(self):
        from agent_workflows import render_stream
        from agent_workflows.runners import codex as codex_runner

        pal = render_stream.Palette(False)
        tool_line = json.dumps(
            {
                "type": "item.completed",
                "item": {
                    "id": "item_probe_1",
                    "type": "command_execution",
                    "command": "pytest -q",
                    "aggregated_output": "",
                    "exit_code": 0,
                    "status": "completed",
                },
            }
        )
        rendered = codex_runner.render_codex_event(tool_line, pal)
        self.assertIsNotNone(rendered)
        assert rendered is not None
        self.assertIn("command_execution", rendered)

        nontool_line = json.dumps(
            {
                "type": "thread.started",
                "thread_id": "019c0de0-0000-7000-8000-000000000001",
            }
        )
        self.assertIsNone(codex_runner.render_codex_event(nontool_line, pal))

        self.assertEqual(
            codex_runner.render_codex_event("not json at all", pal),
            "  not json at all",
        )

    def test_detect_host_capabilities_for_codex_and_codex_runipd(self):
        for host_name in ("codex", "codex_runipd"):
            with self.subTest(host=host_name):
                caps = detect_host_capabilities(host_name)
                self.assertTrue(caps.supports_session_resume)
                self.assertTrue(caps.emits_structured_tool_events)
                self.assertIn("supports_session_resume", caps.probe_notes)
                self.assertIn("emits_structured_tool_events", caps.probe_notes)

                # Platform-independent probes still pass when querying another platform.
                caps_darwin = detect_host_capabilities(
                    host_name, platform_name="darwin"
                )
                self.assertTrue(caps_darwin.supports_session_resume)
                self.assertTrue(caps_darwin.emits_structured_tool_events)


if __name__ == "__main__":
    unittest.main()

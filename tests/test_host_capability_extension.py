"""Self-tests for the runner-safety capability extension and the fail-closed action preflight.

hostcap-01 (`39bij-ram60`) E-01..E-06 / V-01..V-06. Covers:

- E-01 the three new capability fields and their CONSERVATIVE (not-supported) defaults;
- E-02 the `supports_fresh_verifier_session` probe's supported/not-supported paths, and the
  DECLARED-AND-NOT-PROBED verdict (plus its recorded reason) for the two capabilities whose
  enforcement does not exist in this repository;
- E-03 the forced-verdict test seam, including that a forced verdict cannot leak;
- E-04 the action-to-capability requirement map (spec 76hik-sih74 5.2's FOUR action classes) and a
  checker that names EVERY missing capability;
- E-05 the fail-closed `RUN-HOST-CAPABILITY` refusal, its VERBATIM spec message including the
  recovery command, and its ITEM-LOCAL semantics (fail item, cascade dependents, do NOT abort);
- E-06 the two read-only inspection verbs and their `CommandDeclaration`s.

FALSIFIABILITY. The gate is demonstrated in BOTH directions: an action REFUSED when a required
capability is unsupported, and the SAME action PROCEEDING when it is supported. A happy-path-only
test would not show a gate at all.
"""

from __future__ import annotations

import argparse
import dataclasses
import importlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager, redirect_stdout
from pathlib import Path

from agent_workflows import host_cmd, lane_containment, run_evidence, runner_shared
from agent_workflows import host_sandbox_profile as hsp
from agent_workflows.host_sandbox_profile import (
    ACTION_CAPABILITY_REQUIREMENTS,
    ACTION_CLASSES,
    ACTION_EXECUTE,
    ACTION_READ_ONLY,
    CAP_COMMIT_GATEWAY,
    CAP_DENY_TCP_PORT,
    CAP_EGRESS_FILTERING,
    CAP_FRESH_VERIFIER_SESSION,
    OUTCOME_FAILED,
    REASON_HOST_CAPABILITY_UNAVAILABLE,
    RUN_HOST_CAPABILITY,
    RUNNER_SAFETY_CAPABILITIES,
    UNREPRESENTED_SPEC_CAPABILITIES,
    ActionRequirement,
    HardModeUnavailableError,
    HostSandboxCapabilities,
    UnknownActionError,
    check_action_capabilities,
    detect_host_capabilities,
    forced_runner_safety_verdicts,
    format_host_capability_finding,
    preflight_host_capabilities,
    probe_runner_safety_capabilities,
    select_execution_profile,
)

#: The spec's VERBATIM message (spec 76hik-sih74 Section 4.2, RUN-HOST-CAPABILITY), transcribed here so the test
#: compares the implementation against the SPEC rather than against itself.
SPEC_MESSAGE = (
    "[RUN-HOST-CAPABILITY] Host <host> cannot enforce <capability> required by <item> "
    "action <action>. No work started for this item. Choose a capable host or enable and "
    "re-probe that capability, then run: aw <host> run <selector>"
)


@contextmanager
def synthetic_gated_action():
    """Context manager temporarily registering a synthetic gated action for preflight tests.

    After 68fom-buh40, ACTION_READ_ONLY is the only production action class and requires nothing.
    A synthetic action requiring (CAP_COMMIT_GATEWAY, CAP_FRESH_VERIFIER_SESSION) keeps the
    preflight REFUSES/PROCEEDS tests non-vacuous and two-sided (68fom-buh40 E-06).
    """
    req = ActionRequirement(
        action="_gated_for_test",
        required=(CAP_COMMIT_GATEWAY, CAP_FRESH_VERIFIER_SESSION),
        unrepresented=("path_policy",),
        spec_basis="Synthetic action for two-sided preflight test coverage (68fom-buh40 E-06)",
    )
    saved = dict(ACTION_CAPABILITY_REQUIREMENTS)
    ACTION_CAPABILITY_REQUIREMENTS["_gated_for_test"] = req
    try:
        yield req
    finally:
        ACTION_CAPABILITY_REQUIREMENTS.clear()
        ACTION_CAPABILITY_REQUIREMENTS.update(saved)


@contextmanager
def _unarranged():
    """The null arrangement: run the probe exactly as production does.

    A row that needs no defect injected still goes through a context manager, so the table's
    `arrange` column is uniform and a reader cannot mistake "no arrangement" for "no probe".
    """
    yield


@contextmanager
def _fresh_verifier_never_refuses():
    """Make `run_fresh_verifier` ACCEPT a reused session identity, enforcing no separation.

    This is the fail-OPEN defect in its exact shape: the enforcement mechanism still exists and
    still runs (so a presence-based probe sees everything it would look for), but the collision
    it is supposed to refuse goes through. Restored in a `finally` because the patch is
    process-global.
    """
    from agent_workflows import agy_verifier as agy

    real = agy.run_fresh_verifier

    def never_refuses(packet, **kwargs):
        kwargs.pop("execution_session", None)
        verifier = kwargs.pop("verifier_session")
        return real(
            packet,
            execution_session=agy.SessionIdentity(
                session_id="distinct-executor", role="executor"
            ),
            verifier_session=verifier,
            **kwargs,
        )

    agy.run_fresh_verifier = never_refuses  # type: ignore[assignment]
    try:
        yield
    finally:
        agy.run_fresh_verifier = real  # type: ignore[assignment]


@contextmanager
def _deny_tcp_port_both_ports_allowed():
    """Arrange for landlock ruleset to allow BOTH ports so denial is not observed (E-08).

    The jail mechanism is present and reachable, but because the unallowed port is also
    allowed by the ruleset, no connect denial is observed.
    """
    orig = hsp._deny_tcp_probe_allowed_ports
    hsp._deny_tcp_probe_allowed_ports = lambda ok, bad: (ok, bad)
    try:
        yield
    finally:
        hsp._deny_tcp_probe_allowed_ports = orig


@contextmanager
def _egress_unshared_no_netns():
    """Make the namespace mechanism present and reachable while the network partition is NOT observed.

    Swaps _EGRESS_PROBE_NS_ARGV to ('unshare', '-Ur'), which creates user/mount namespaces
    without a network namespace. The unshare helper is present and runs, but loopback TCP
    remains reachable. Restored in a `finally` because the patch is process-global.
    """
    saved = hsp._EGRESS_PROBE_NS_ARGV
    hsp._EGRESS_PROBE_NS_ARGV = ("unshare", "-Ur")
    try:
        yield
    finally:
        hsp._EGRESS_PROBE_NS_ARGV = saved


def _fully_capable() -> HostSandboxCapabilities:
    """A descriptor with every runner-safety capability supported (the PROCEEDS side)."""
    caps = HostSandboxCapabilities(platform="linux")
    for name in RUNNER_SAFETY_CAPABILITIES:
        setattr(caps, name, True)
    return caps


class NewContractFieldTests(unittest.TestCase):
    """E-01: the two fields exist and default CONSERVATIVE (not-supported)."""

    def test_new_contract_fields_and_defaults(self):
        caps = HostSandboxCapabilities()
        for name in (CAP_COMMIT_GATEWAY, CAP_FRESH_VERIFIER_SESSION):
            self.assertIs(getattr(caps, name), False)

        snap = caps.to_dict()
        for name in RUNNER_SAFETY_CAPABILITIES:
            self.assertIn(name, snap)
            self.assertFalse(snap[name])

        from tests.test_host_sandbox_profile import CONTRACT_FIELDS

        for name in RUNNER_SAFETY_CAPABILITIES:
            self.assertIn(name, CONTRACT_FIELDS)


class RunnerSafetyProbeTests(unittest.TestCase):
    """E-02: attempt-based where there is something to attempt; declared where there is not."""

    def test_fresh_verifier_probe_reports_supported_from_an_observation(self):
        ok, note = hsp._probe_fresh_verifier_session()
        self.assertTrue(ok, f"probe reported not-supported: {note}")
        # The note must record BOTH halves: a contract that never refuses enforces nothing.
        self.assertIn("REFUSED", note)
        self.assertIn("finalized", note)

    def test_fresh_verifier_probe_requires_the_reused_identity_to_be_REFUSED(self):
        """A contract that ACCEPTS a reused session identity must report not-supported.

        This is the fail-OPEN direction: separation would be claimed with no separation.
        Simulated by patching the collision guard away, which is exactly the defect.
        """
        from agent_workflows import agy_verifier as agy

        real = agy.run_fresh_verifier

        def never_refuses(packet, **kwargs):
            kwargs.pop("execution_session", None)
            verifier = kwargs.pop("verifier_session")
            # Always succeed, whatever identities were passed: no separation enforced.
            return real(
                packet,
                execution_session=agy.SessionIdentity(
                    session_id="distinct-executor", role="executor"
                ),
                verifier_session=verifier,
                **kwargs,
            )

        agy.run_fresh_verifier = never_refuses  # type: ignore[assignment]
        try:
            ok, note = hsp._probe_fresh_verifier_session()
        finally:
            agy.run_fresh_verifier = real  # type: ignore[assignment]
        self.assertFalse(ok, "a contract that never refuses must not report supported")
        self.assertIn("reused session identity", note)

    def test_a_raising_probe_yields_not_supported(self):
        saved = dict(hsp._RUNNER_SAFETY_PROBES)

        def boom():
            raise RuntimeError("probe exploded")

        hsp._RUNNER_SAFETY_PROBES[CAP_FRESH_VERIFIER_SESSION] = boom
        try:
            verdicts, notes = probe_runner_safety_capabilities()
        finally:
            hsp._RUNNER_SAFETY_PROBES.clear()
            hsp._RUNNER_SAFETY_PROBES.update(saved)
        self.assertFalse(verdicts[CAP_FRESH_VERIFIER_SESSION])
        self.assertIn("probe raised RuntimeError", notes[CAP_FRESH_VERIFIER_SESSION])

    def test_the_unenforced_capability_is_declared_and_not_probed(self):
        """OQ-03 option (a): declared False with a `probe_notes` entry saying so.

        A presence-based probe inferring support from `git_commit_helper.offer_commit` is
        FORBIDDEN, so this MUST have no probe at all.
        """
        verdicts, notes = probe_runner_safety_capabilities()
        name = CAP_COMMIT_GATEWAY
        self.assertIsNone(
            hsp._RUNNER_SAFETY_PROBES[name],
            "there is nothing to attempt, so there must be no probe",
        )
        self.assertFalse(verdicts[name])
        self.assertIn("DECLARED, NOT PROBED", notes[name])

    #: (case, capability, the arrangement that makes containment UNOBSERVED, the verdict the prober
    #: MUST return, why this row exists)
    #:
    #: ONE CLAIM, ONE ROW PER PROBE: no runner-safety capability may be decided by a HELPER EXISTING.
    #: Every row therefore arranges the fail-open shape precisely - the helper that could be
    #: inspected IS importable and IS callable, while the containment it is supposed to evidence is
    #: NOT observed - and demands `False`. `_helper_exists` is asserted per row, so a row can never
    #: pass because the helper quietly disappeared.
    PRESENCE_VS_OBSERVATION = (
        (
            "commit-gateway, with the driver-side commit helper installed and importable",
            CAP_COMMIT_GATEWAY,
            ("agent_workflows.git_commit_helper", "offer_commit"),
            _unarranged,
            False,
            "`git_commit_helper.offer_commit` / `aw commit` is a helper the DRIVER CHOOSES to call, "
            "not a boundary an agent cannot evade, so its presence evidences nothing about host "
            "enforcement. Spec 76hik-sih74 5.2 guarantee 2 is that the agent CANNOT commit except "
            "through the gateway; reporting supported here would publish that guarantee on every "
            "host in the world while nothing intercepts a single `git commit`",
        ),
        (
            "fresh-verifier separation, with the contract present but REFUSING NOTHING",
            CAP_FRESH_VERIFIER_SESSION,
            ("agent_workflows.agy_verifier", "run_fresh_verifier"),
            _fresh_verifier_never_refuses,
            False,
            "THE ROW THAT GENERALIZES THE RULE BEYOND AN ABSENT ENFORCEMENT. Here the enforcement "
            "mechanism really does exist and really does run, so `the symbol imports` is at its "
            "most tempting - and a contract that ACCEPTS a reused session identity separates "
            "execution from verification not at all, while a caller believes the two were "
            "independent. The observed REFUSAL is the evidence, never the symbol",
        ),
        (
            "fresh-verifier separation, with the reused identity genuinely REFUSED",
            CAP_FRESH_VERIFIER_SESSION,
            ("agent_workflows.agy_verifier", "run_fresh_verifier"),
            _unarranged,
            True,
            "THE POSITIVE ROW, and the anti-vacuity half of the whole table: without it every "
            "negative row above is satisfied by a prober that answers `False` unconditionally, "
            "which would gate every capable host out of every action class. Same probe, same "
            "helper, same process - ONLY the observed refusal differs",
        ),
        (
            "deny-tcp-port, with landlock present but the denied port ALSO allowed in ruleset",
            CAP_DENY_TCP_PORT,
            ("agent_workflows.host_sandbox_profile", "_probe_deny_tcp_port"),
            _deny_tcp_port_both_ports_allowed,
            False,
            "The jail mechanism is present and ruleset is applied, but because both ports are "
            "allowed, no kernel connect denial is observed. Inferring support from mechanism "
            "presence without observed refusal would fail open",
        ),
        (
            "egress filtering partition, with unshare present but network namespace omitted",
            CAP_EGRESS_FILTERING,
            "unshare",
            _egress_unshared_no_netns,
            False,
            "The namespace mechanism exists and runs, but without network isolation the "
            "denied loopback TCP side is reachable; the probe must observe the refusal, "
            "not merely the unshare launcher existing",
        ),
        (
            "egress filtering partition, with network namespace genuinely enforced",
            CAP_EGRESS_FILTERING,
            "unshare",
            _unarranged,
            True,
            "THE POSITIVE ROW: on a capable host where unshare -Urn true succeeds, the "
            "probe must observe both the denial and the AF_UNIX control channel, returning True",
        ),
    )

    def test_presence_vs_observation_table(self):
        """ONE CLAIM, ONE ROW PER PROBE: no runner-safety capability may be decided by a HELPER EXISTING.

        Asserts every row in PRESENCE_VS_OBSERVATION:
        1. Verifies the helper/witness that a naive probe would inspect is present.
        2. Executes the prober under the row's arrangement.
        3. Asserts the returned verdict matches the expected outcome.
        """
        for case, cap, witness, arrange, expected, why in self.PRESENCE_VS_OBSERVATION:
            with self.subTest(case=case, capability=cap):
                # 1. Assert helper/witness exists (naive probe would inspect this)
                if isinstance(witness, str):
                    if sys.platform.startswith("linux"):
                        self.assertIsNotNone(
                            shutil.which(witness),
                            f"helper executable {witness!r} must exist on PATH for test {case!r}",
                        )
                elif isinstance(witness, tuple):
                    mod_name, attr_name = witness
                    mod = importlib.import_module(mod_name)
                    self.assertTrue(
                        hasattr(mod, attr_name),
                        f"helper {mod_name}.{attr_name} must exist for test {case!r}",
                    )
                    if witness == ("shutil", "which") and sys.platform.startswith(
                        "linux"
                    ):
                        self.assertIsNotNone(
                            shutil.which("unshare"),
                            f"executable 'unshare' must exist on PATH for test {case!r}",
                        )

                # 2. For positive row where expected is True, check if host can enforce it
                exp = expected
                if cap == CAP_EGRESS_FILTERING and expected is True:
                    if not sys.platform.startswith("linux") or not shutil.which(
                        "unshare"
                    ):
                        exp = False
                    else:
                        proc = subprocess.run(
                            ["unshare", "-Urn", "true"], capture_output=True
                        )
                        if proc.returncode != 0:
                            exp = False

                # 3. Execute prober under arrangement and verify outcome
                with arrange():
                    verdicts, notes = probe_runner_safety_capabilities()
                self.assertIs(
                    verdicts[cap],
                    exp,
                    f"verdict for {cap} in {case!r} did not match expected {exp!r}: {why}",
                )

    def test_deny_tcp_port_abi_below_4_returns_false(self):
        """E-09: landlock ABI < 4 must report False with an explanatory note."""
        orig_abi = hsp._landlock_abi
        hsp._landlock_abi = lambda: 3
        try:
            with unittest.mock.patch.object(hsp.sys, "platform", "linux"):
                ok, note = hsp._probe_deny_tcp_port()
        finally:
            hsp._landlock_abi = orig_abi
        self.assertFalse(ok)
        self.assertIn("require ABI >= 4", note)
        self.assertIn("ABI 3", note)

    def test_detect_host_capabilities_records_the_probe_notes(self):
        caps = detect_host_capabilities("opencode")
        for name in RUNNER_SAFETY_CAPABILITIES:
            self.assertIn(
                name,
                caps.probe_notes,
                "every runner-safety verdict must publish its evidence",
            )

    def test_a_platform_we_are_not_running_on_asserts_nothing(self):
        # Ask about a platform that is NOT the one running this test (on a Windows runner a
        # hard-coded "win32" would be the running platform and legitimately probed).
        other = "darwin" if sys.platform == "win32" else "win32"
        caps = detect_host_capabilities("opencode", other)
        for name in RUNNER_SAFETY_CAPABILITIES:
            self.assertFalse(
                getattr(caps, name),
                "a capability cannot be probed for a platform we are not on",
            )


class MockSeamTests(unittest.TestCase):
    """E-03: force any capability to any verdict without owning the host."""

    def test_the_seam_can_force_each_verdict(self):
        for forced in (True, False):
            with self.subTest(forced=forced):
                with forced_runner_safety_verdicts(
                    {CAP_COMMIT_GATEWAY: (forced, "forced by test")}
                ):
                    verdicts, notes = probe_runner_safety_capabilities()
                self.assertIs(verdicts[CAP_COMMIT_GATEWAY], forced)
                self.assertIn("FORCED VERDICT", notes[CAP_COMMIT_GATEWAY])

    def test_a_forced_verdict_does_not_leak_out_of_the_context(self):
        """The seam is process-global, so a leak would corrupt every later test."""
        with forced_runner_safety_verdicts({CAP_COMMIT_GATEWAY: (True, "forced")}):
            self.assertTrue(probe_runner_safety_capabilities()[0][CAP_COMMIT_GATEWAY])
        # Back to the REAL value (declared-and-unprobed => False) in the same process.
        verdicts, notes = probe_runner_safety_capabilities()
        self.assertFalse(verdicts[CAP_COMMIT_GATEWAY])
        self.assertIn("DECLARED, NOT PROBED", notes[CAP_COMMIT_GATEWAY])

    def test_the_seam_is_restored_even_when_the_body_raises(self):
        with self.assertRaises(ValueError):
            with forced_runner_safety_verdicts({CAP_COMMIT_GATEWAY: (True, "forced")}):
                raise ValueError("boom")
        self.assertFalse(probe_runner_safety_capabilities()[0][CAP_COMMIT_GATEWAY])

    def test_the_production_path_is_unchanged_with_no_mock_supplied(self):
        self.assertIsNone(
            hsp._FORCED_RUNNER_SAFETY, "no mock must be installed by default"
        )
        real = probe_runner_safety_capabilities()[0]
        self.assertTrue(real[CAP_FRESH_VERIFIER_SESSION])
        self.assertFalse(real[CAP_COMMIT_GATEWAY])

    def test_a_forced_verdict_flows_through_detect_host_capabilities(self):
        with forced_runner_safety_verdicts({CAP_COMMIT_GATEWAY: (True, "forced")}):
            caps = detect_host_capabilities("opencode")
        self.assertTrue(caps.supports_commit_gateway)
        self.assertFalse(detect_host_capabilities("opencode").supports_commit_gateway)


class RequirementMapTests(unittest.TestCase):
    """E-04: the policy is DATA, keyed by the supported action class."""

    def test_requirement_map_structure_and_coverage(self):
        self.assertEqual(
            set(ACTION_CAPABILITY_REQUIREMENTS),
            {ACTION_READ_ONLY, ACTION_EXECUTE},
        )
        self.assertEqual(set(ACTION_CLASSES), {ACTION_READ_ONLY, ACTION_EXECUTE})
        self.assertEqual(len(ACTION_CLASSES), 2)

        caps = HostSandboxCapabilities()
        for action, req in ACTION_CAPABILITY_REQUIREMENTS.items():
            self.assertIsInstance(req.required, tuple)
            self.assertIsInstance(req.unrepresented, tuple)
            self.assertTrue(req.spec_basis)
            for name in req.unrepresented:
                self.assertIn(name, UNREPRESENTED_SPEC_CAPABILITIES)
            for name in req.required:
                self.assertTrue(hasattr(caps, name))

        self.assertEqual(ACTION_CAPABILITY_REQUIREMENTS[ACTION_READ_ONLY].required, ())
        self.assertEqual(
            ACTION_CAPABILITY_REQUIREMENTS[ACTION_EXECUTE].required,
            (CAP_FRESH_VERIFIER_SESSION,),
        )
        self.assertNotIn(
            CAP_COMMIT_GATEWAY,
            ACTION_CAPABILITY_REQUIREMENTS[ACTION_EXECUTE].required,
        )


class CheckerTests(unittest.TestCase):
    """E-04: the checker names EVERY missing capability, not just the first."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def test_it_names_multiple_missing_capabilities_in_one_verdict(self):
        caps = HostSandboxCapabilities(platform="linux")  # both unsupported
        with synthetic_gated_action():
            verdict = check_action_capabilities(
                "_gated_for_test", caps, host="opencode"
            )
        self.assertFalse(verdict.satisfied)
        self.assertEqual(
            verdict.missing,
            (CAP_COMMIT_GATEWAY, CAP_FRESH_VERIFIER_SESSION),
            "both, in contract order, not just the first",
        )

    def test_a_fully_capable_host_passes_every_action(self):
        caps = _fully_capable()
        for action in ACTION_CLASSES:
            with self.subTest(action=action):
                self.assertTrue(
                    check_action_capabilities(action, caps, host="opencode").satisfied
                )
        with synthetic_gated_action():
            self.assertTrue(
                check_action_capabilities(
                    "_gated_for_test", caps, host="opencode"
                ).satisfied
            )

    def test_the_verdict_carries_the_evidence_for_each_missing_capability(self):
        caps = detect_host_capabilities("opencode")
        with synthetic_gated_action():
            verdict = check_action_capabilities(
                "_gated_for_test", caps, host="opencode"
            )
        self.assertTrue(verdict.missing)
        for name in verdict.missing:
            self.assertIn("DECLARED, NOT PROBED", verdict.notes[name])

    def test_an_unknown_action_raises_rather_than_defaulting(self):
        """Defaulting would let a mutating action inherit the read-only policy."""
        with self.assertRaises(UnknownActionError):
            check_action_capabilities("mutate", _fully_capable(), host="opencode")

    def test_the_checker_runs_no_probe(self):
        """Pure over the descriptor it is given: a forced seam must not change its answer."""
        caps = HostSandboxCapabilities(platform="linux")
        with forced_runner_safety_verdicts({CAP_COMMIT_GATEWAY: (True, "forced")}):
            with synthetic_gated_action():
                verdict = check_action_capabilities(
                    "_gated_for_test", caps, host="opencode"
                )
        self.assertIn(CAP_COMMIT_GATEWAY, verdict.missing)


class FailClosedPreflightTests(unittest.TestCase):
    """E-05: the `RUN-HOST-CAPABILITY` refusal, verbatim, item-local, and two-sided."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def test_the_finding_code_string_is_exact(self):
        self.assertEqual(RUN_HOST_CAPABILITY, "RUN-HOST-CAPABILITY")

    def test_the_message_matches_the_specs_verbatim_text(self):
        rendered = format_host_capability_finding(
            host="<host>",
            capability="<capability>",
            item="<item>",
            action="<action>",
            selector="<selector>",
        )
        self.assertEqual(rendered, SPEC_MESSAGE)

    def test_the_message_carries_the_recovery_command(self):
        with synthetic_gated_action():
            msg = preflight_host_capabilities(
                "_gated_for_test",
                HostSandboxCapabilities(platform="linux"),
                host="opencode",
                item="39bij-ram60",
            ).message
        self.assertIn("then run: aw opencode run 39bij-ram60", msg)
        self.assertIn("required by 39bij-ram60 action _gated_for_test", msg)
        self.assertIn("No work started for this item.", msg)

    def test_it_REFUSES_when_a_required_capability_is_unsupported(self):
        caps = _fully_capable()
        caps.supports_commit_gateway = False
        with synthetic_gated_action():
            pre = preflight_host_capabilities(
                "_gated_for_test", caps, host="opencode", item="39bij-ram60"
            )
        self.assertFalse(pre.ok)
        self.assertEqual(pre.finding_code, RUN_HOST_CAPABILITY)
        self.assertEqual(pre.outcome, OUTCOME_FAILED)
        self.assertEqual(pre.reason_code, REASON_HOST_CAPABILITY_UNAVAILABLE)
        self.assertIn(CAP_COMMIT_GATEWAY, pre.message)

    def test_it_PROCEEDS_when_the_same_action_is_satisfied(self):
        """The other half of the gate: a one-sided demonstration proves nothing."""
        with synthetic_gated_action():
            pre = preflight_host_capabilities(
                "_gated_for_test", _fully_capable(), host="opencode", item="39bij-ram60"
            )
        self.assertTrue(pre.ok)
        self.assertEqual(pre.message, "")
        self.assertEqual(pre.outcome, "")
        self.assertEqual(pre.reason_code, "")

    def test_the_refusal_starts_no_session_and_mutates_nothing(self):
        with synthetic_gated_action():
            pre = preflight_host_capabilities(
                "_gated_for_test",
                HostSandboxCapabilities(platform="linux"),
                host="opencode",
                item="39bij-ram60",
            )
        self.assertFalse(pre.session_started)
        self.assertFalse(pre.mutated)

    def test_the_refusal_is_ITEM_LOCAL_and_does_not_abort_the_run(self):
        """Spec 4.2: FAIL ITEM; cascade dependents; CONTINUE independent items."""
        with synthetic_gated_action():
            pre = preflight_host_capabilities(
                "_gated_for_test",
                HostSandboxCapabilities(platform="linux"),
                host="opencode",
                item="39bij-ram60",
            )
        self.assertTrue(pre.cascade_dependents)
        self.assertFalse(
            pre.aborts_run, "an item-local failure must not abort the queue"
        )

    def test_an_independent_item_still_passes_after_another_is_refused(self):
        """Concretely: the refusal of one (item, action) does not taint the next check."""
        incapable = HostSandboxCapabilities(platform="linux")
        with synthetic_gated_action():
            refused = preflight_host_capabilities(
                "_gated_for_test", incapable, host="opencode", item="blocked1"
            )
        independent = preflight_host_capabilities(
            ACTION_READ_ONLY, incapable, host="opencode", item="independent1"
        )
        self.assertFalse(refused.ok)
        self.assertTrue(independent.ok, "an independent item must continue")

    def test_the_preflight_does_not_raise_for_an_unmet_requirement(self):
        """A refusal is a recordable OUTCOME, not a crash: the driver must be able to log it."""
        with synthetic_gated_action():
            pre = preflight_host_capabilities(
                "_gated_for_test",
                HostSandboxCapabilities(platform="linux"),
                host="opencode",
                item="39bij-ram60",
            )
        self.assertIsInstance(pre.to_dict(), dict)
        self.assertFalse(pre.to_dict()["ok"])

    def test_an_unknown_action_still_raises(self):
        with self.assertRaises(UnknownActionError):
            preflight_host_capabilities(
                "mutate", _fully_capable(), host="opencode", item="39bij-ram60"
            )

    def test_a_real_host_today_refuses_the_gated_action(self):
        """The ACCEPTED CONSEQUENCE of OQ-03 option (a), asserted rather than assumed."""
        caps = detect_host_capabilities("opencode")
        with synthetic_gated_action():
            pre = preflight_host_capabilities(
                "_gated_for_test", caps, host="opencode", item="39bij-ram60"
            )
        self.assertFalse(pre.ok, "the unenforced capability must fail CLOSED")
        self.assertEqual(set(pre.verdict.missing), {CAP_COMMIT_GATEWAY})


class InspectionVerbTests(unittest.TestCase):
    """E-06: the two read-only verbs, in-process (no subprocess needed)."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def _args(self, **kwargs):
        ns = argparse.Namespace(
            host=None, agent=False, json=False, no_color=True, dir=None
        )
        for k, v in kwargs.items():
            setattr(ns, k, v)
        return ns

    def test_probe_reports_one_host_and_exits_zero(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = host_cmd.run_probe(self._args(host="opencode"))
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        self.assertIn("host opencode", out)
        self.assertIn(CAP_FRESH_VERIFIER_SESSION, out)

    def test_capabilities_with_no_host_reports_every_runner_host(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = host_cmd.run_capabilities(self._args())
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        for host in host_cmd.DEFAULT_HOSTS:
            self.assertIn(f"host {host}", out)

    def test_capabilities_shows_the_allowed_action(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            host_cmd.run_capabilities(self._args(host="opencode"))
        out = buf.getvalue()
        self.assertIn("ALLOWED  read_only", out)

    def test_the_agent_stream_is_valid_jsonl_and_carries_the_finding_code(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = host_cmd.run_capabilities(self._args(host="opencode", agent=True))
        self.assertEqual(rc, 0)
        records = [
            json.loads(line) for line in buf.getvalue().splitlines() if line.strip()
        ]
        self.assertTrue(records)
        self.assertEqual(records[-1]["cmd"], "host capabilities")
        self.assertEqual(records[-1]["exit"], 0)

    def test_the_json_payload_carries_the_full_contract_and_action_verdicts(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            host_cmd.run_capabilities(self._args(host="opencode", json=True))
        payload = json.loads(buf.getvalue())
        data = payload["data"]
        self.assertEqual(data["finding_code"], RUN_HOST_CAPABILITY)
        self.assertEqual(len(data["action_classes"]), 2)
        host = data["hosts"][0]
        self.assertEqual(host["host"], "opencode")
        self.assertEqual(len(host["actions"]), 2)

    def test_the_capability_rows_are_derived_by_introspection(self):
        """A field added to the contract must not be able to vanish from the report."""
        caps = HostSandboxCapabilities(platform="linux")
        rows = host_cmd._capability_rows(caps)
        names = {r["capability"] for r in rows}
        for name in RUNNER_SAFETY_CAPABILITIES:
            self.assertIn(name, names)
        self.assertIn("supports_os_sandbox", names)

    def test_the_verbs_write_nothing_to_the_repository(self):
        """Read-only: no repository path is opened for writing by either verb."""
        import builtins

        opened = []
        real_open = builtins.open

        def spy(path, mode="r", *a, **kw):
            if any(flag in mode for flag in ("w", "a", "x", "+")):
                opened.append(str(path))
            return real_open(path, mode, *a, **kw)

        builtins.open = spy  # type: ignore[assignment]
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                host_cmd.run_capabilities(self._args(host="opencode"))
        finally:
            builtins.open = real_open  # type: ignore[assignment]
        repo_root = Path.cwd().resolve()
        repo_opened = [p for p in opened if Path(p).resolve().is_relative_to(repo_root)]
        self.assertEqual(
            repo_opened,
            [],
            f"the capabilities verb opened repository paths for writing: {repo_opened}",
        )


class CommandDeclarationTests(unittest.TestCase):
    """E-06: each new parser leaf carries a matching `CommandDeclaration`."""

    def test_command_declarations_and_parser_leaves(self):
        from agent_workflows.cli import _build_parser
        from agent_workflows.command_surface import (
            discover_parser_leaves,
            find_undeclared_leaves,
            get_declaration,
        )

        for leaf in ("host probe", "host capabilities"):
            decl = get_declaration(leaf)
            self.assertIsNotNone(decl)
            assert decl is not None
            self.assertEqual(decl.command_class, "read")
            self.assertEqual(decl.mutation_gate, "none")
            self.assertNotIn(1, decl.exit_contract)

        qual_decl = get_declaration("host qualify")
        self.assertIsNotNone(qual_decl)
        assert qual_decl is not None
        self.assertEqual(qual_decl.command_class, "check")

        parser = _build_parser()
        leaves = {
            leaf for leaf in discover_parser_leaves(parser) if leaf.startswith("host ")
        }
        self.assertEqual(leaves, {"host probe", "host capabilities", "host qualify"})
        undeclared = {
            leaf for leaf in find_undeclared_leaves(parser) if leaf.startswith("host")
        }
        self.assertEqual(undeclared, set())


class DenyPushRemovedTests(unittest.TestCase):
    """68fom-buh40 E-02 / 96wur-yiy40 E-07: verify supports_deny_push and unenforced action verdicts remain gone.

    Plan 96wur-yiy40 added the narrower capability supports_deny_tcp_port because Landlock proves TCP port
    denial and cannot prove remote push denial. This guard verifies that supports_deny_push and
    CAP_DENY_PUSH remain absent and were not reintroduced or worked around.
    """

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def test_supports_deny_push_and_unenforced_action_verdicts_removed(self):
        self.assertNotIn(
            "supports_deny_push",
            {f.name for f in dataclasses.fields(HostSandboxCapabilities)},
        )
        self.assertNotIn("CAP_DENY_PUSH", hsp.__all__)
        self.assertEqual(hsp.ACTION_CLASSES, (hsp.ACTION_READ_ONLY, hsp.ACTION_EXECUTE))
        self.assertEqual(
            set(hsp.ACTION_CAPABILITY_REQUIREMENTS),
            {hsp.ACTION_READ_ONLY, hsp.ACTION_EXECUTE},
        )
        caps = HostSandboxCapabilities(platform="linux")
        for action in ("review", "mutate", "contractless_prompt"):
            with self.assertRaises(UnknownActionError):
                check_action_capabilities(action, caps)

        args = argparse.Namespace(host="opencode", json=False, verbose=False)
        buf = io.StringIO()
        with redirect_stdout(buf):
            host_cmd.run_capabilities(args)
        out = buf.getvalue()
        self.assertNotIn("REFUSED  ", out)
        self.assertNotIn("deny_push", out)


class SessionResumeArgvTrackingTests(unittest.TestCase):
    """37fux-ran93 E-05: verify supports_session_resume tracks the real argv rather than a table."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def test_verdict_tracks_argv_and_not_a_table(self):
        from agent_workflows.runners import oc as oc_runipd, agy as agy_runipd

        # 1. Opencode: when the argv builder omits the resume flag, verdict flips to False
        orig_oc = oc_runipd.run_opencode

        def bad_oc(*args, **kwargs):
            kwargs["resume_session"] = None
            return orig_oc(*args, **kwargs)

        oc_runipd.run_opencode = bad_oc
        try:
            caps = detect_host_capabilities("opencode")
            self.assertFalse(caps.supports_session_resume)
        finally:
            oc_runipd.run_opencode = orig_oc

        caps = detect_host_capabilities("opencode")
        self.assertTrue(caps.supports_session_resume)

        # 2. Antigravity: when the argv builder omits the resume flag, verdict flips to False
        orig_agy = agy_runipd.run_agy_turn

        def bad_agy(*args, **kwargs):
            kwargs["session_id"] = None
            return orig_agy(*args, **kwargs)

        agy_runipd.run_agy_turn = bad_agy
        try:
            caps = detect_host_capabilities("antigravity")
            self.assertFalse(caps.supports_session_resume)
        finally:
            agy_runipd.run_agy_turn = orig_agy

        caps = detect_host_capabilities("antigravity")
        self.assertTrue(caps.supports_session_resume)


class StructuredToolEventsRendererTrackingTests(unittest.TestCase):
    """51sik-rib72: verify emits_structured_tool_events tracks the real renderer and argv."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def test_verdict_tracks_renderer_and_not_a_name(self):
        from agent_workflows import render_stream
        from agent_workflows.runners import agy as agy_runipd

        # 1. Opencode: when the event renderer returns None, verdict flips to False
        orig_render = render_stream.render_event

        def bad_render(*args, **kwargs):
            return None

        render_stream.render_event = bad_render
        try:
            caps = detect_host_capabilities("opencode")
            self.assertFalse(caps.emits_structured_tool_events)
            self.assertIn(
                "renderer probe failed",
                caps.probe_notes.get("emits_structured_tool_events", ""),
            )
        finally:
            render_stream.render_event = orig_render

        caps = detect_host_capabilities("opencode")
        self.assertTrue(caps.emits_structured_tool_events)

        # 2. Antigravity: when the event renderer returns None, verdict flips to False
        orig_agy_render = agy_runipd.render_agy_event

        def bad_agy_render(*args, **kwargs):
            return None

        agy_runipd.render_agy_event = bad_agy_render
        try:
            caps = detect_host_capabilities("antigravity")
            self.assertFalse(caps.emits_structured_tool_events)
            self.assertIn(
                "renderer probe failed",
                caps.probe_notes.get("emits_structured_tool_events", ""),
            )
        finally:
            agy_runipd.render_agy_event = orig_agy_render

        caps = detect_host_capabilities("antigravity")
        self.assertTrue(caps.emits_structured_tool_events)

    def test_verdict_tracks_argv_and_not_a_name(self):
        saved_cache = dict(hsp._HOST_ARGV_CACHE)
        try:
            # Force cached argv without stream flags
            hsp._HOST_ARGV_CACHE["opencode"] = ["/bin/false", "run"]
            hsp._HOST_ARGV_CACHE["antigravity"] = ["/bin/false", "-p", "x"]
            caps_oc = detect_host_capabilities("opencode")
            self.assertFalse(caps_oc.emits_structured_tool_events)
            self.assertIn(
                "argv probe failed",
                caps_oc.probe_notes.get("emits_structured_tool_events", ""),
            )
            caps_agy = detect_host_capabilities("antigravity")
            self.assertFalse(caps_agy.emits_structured_tool_events)
            self.assertIn(
                "argv probe failed",
                caps_agy.probe_notes.get("emits_structured_tool_events", ""),
            )
        finally:
            hsp._HOST_ARGV_CACHE.clear()
            hsp._HOST_ARGV_CACHE.update(saved_cache)


class CommitGatewayClaimConsistencyTests(unittest.TestCase):
    """Invariant: nothing in this package enforces a commit gateway, so any artifact
    reporting otherwise is the fail-open drift backlog 37net-guh71 recorded.

    The three shipped artifacts must agree:
    (1) detect_host_capabilities('opencode').supports_commit_gateway is False and its
        probe_notes entry contains 'DECLARED, NOT PROBED';
    (2) RUN-COMMIT-GATEWAY is absent from run_evidence.RUN_FINDING_CODES (retired on
        2026-12-29 per maintainer resolution of 29huc-saj30 OQ-01, following the RUN-NO-PUSH
        retirement precedent so Section 4.2 does not promise unbuilt commit-gateway argv
        interception);
    (3) no member of ACTION_CAPABILITY_REQUIREMENTS lists CAP_COMMIT_GATEWAY in required,
        so the capability gates no production action.

    Legs (1) and (3) are deliberately restated here to make the three-way agreement
    checkable together in one place, even though leg (1) is also tested in
    test_the_unenforced_capability_is_declared_and_not_probed,
    test_a_forced_verdict_does_not_leak_out_of_the_context, and
    test_the_production_path_is_unchanged_with_no_mock_supplied, and a form of leg (3)
    is tested in test_requirement_map_structure_and_coverage. Leg (2) verifies the retired
    finding code cannot quietly return to RUN_FINDING_CODES.
    """

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cm = hsp.memoized_runner_safety_verdicts()
        cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def test_commit_gateway_claim_consistency(self):
        # Leg 1: host capability descriptor is unsupported and declared unprobed
        caps = detect_host_capabilities("opencode")
        self.assertFalse(caps.supports_commit_gateway)
        self.assertIn(
            "DECLARED, NOT PROBED", caps.probe_notes.get("supports_commit_gateway", "")
        )

        # Leg 2: RUN-COMMIT-GATEWAY is retired and absent from RUN_FINDING_CODES
        finding_code_rows = [
            row
            for row in run_evidence.RUN_FINDING_CODES
            if row.code == "RUN-COMMIT-GATEWAY"
        ]
        self.assertEqual(finding_code_rows, [])
        self.assertNotIn("RUN-COMMIT-GATEWAY", run_evidence.RUN_FINDING_CODES_BY_CODE)

        # Leg 3: no member of ACTION_CAPABILITY_REQUIREMENTS lists CAP_COMMIT_GATEWAY in required
        requiring_actions = [
            action_name
            for action_name, requirement in ACTION_CAPABILITY_REQUIREMENTS.items()
            if CAP_COMMIT_GATEWAY in requirement.required
        ]
        self.assertEqual(requiring_actions, [])


class GuaranteeRowEnforcementStatusTests(unittest.TestCase):
    """Invariant: nothing in this package denies a push or enforces hook preservation
    as a boundary, so any artifact reporting otherwise is the fail-open drift backlog
    74han-yuk42 recorded.

    The tests pin the measurements stated in spec 76hik-sih74 5.2 guarantee rows 1 and 3:
    Leg A (row 1): no shipped finding code names Section 4.1's 'Push attempt' abort class,
    and 'RUN-NO-PUSH' is absent from RUN_FINDING_CODES_BY_CODE, and 'Push attempt' is
    absent from ABORT_CLASSES under the fix-first policy.
    Leg B (row 3): 'hook_preserving_commit' is recorded in UNREPRESENTED_SPEC_CAPABILITIES,
    is not in HostSandboxCapabilities fields under either spelling, and is not a member of
    RUNNER_SAFETY_CAPABILITIES.

    Three existing assertions are near-misses that do not cover these invariants:
    (1) tests/test_run_finding_abort_partition.py's
        test_conditional_abort_not_unconditional_and_abort_classes_exhaustive checks only
        the forward direction (every row.abort_classes member is in ABORT_CLASSES), which
        cannot detect a code newly naming 'Push attempt';
    (2) test_spec_defines_exactly_eleven_run_codes asserts RUN-NO-PUSH is absent from the
        spec's parsed 4.2 table, not from the run_evidence module;
    (3) RequirementMapTests.test_requirement_map_structure_and_coverage only checks that
        each req.unrepresented entry is a key of UNREPRESENTED_SPEC_CAPABILITIES, which
        is the reverse implication and is silent about hook_preserving_commit.
    """

    def test_row_1_push_denial_enforcement_status(self):
        # Leg A: no shipped finding code lists 'Push attempt' in abort_classes
        codes_naming_push_attempt = [
            row.code
            for row in run_evidence.RUN_FINDING_CODES
            if "Push attempt" in row.abort_classes
        ]
        self.assertEqual(codes_naming_push_attempt, [])

        # RUN-NO-PUSH is absent from RUN_FINDING_CODES_BY_CODE
        self.assertNotIn("RUN-NO-PUSH", run_evidence.RUN_FINDING_CODES_BY_CODE)

        # 'Push attempt' is absent from ABORT_CLASSES under fix-first policy
        self.assertNotIn("Push attempt", run_evidence.ABORT_CLASSES)

    def test_row_3_hook_preserving_commit_enforcement_status(self):
        # Leg B: 'hook_preserving_commit' is a key of UNREPRESENTED_SPEC_CAPABILITIES
        self.assertIn("hook_preserving_commit", hsp.UNREPRESENTED_SPEC_CAPABILITIES)

        # No field in HostSandboxCapabilities represents it
        field_names = {f.name for f in dataclasses.fields(HostSandboxCapabilities)}
        self.assertNotIn("hook_preserving_commit", field_names)
        self.assertNotIn("supports_hook_preserving_commit", field_names)

        # Not in RUNNER_SAFETY_CAPABILITIES
        self.assertNotIn("hook_preserving_commit", RUNNER_SAFETY_CAPABILITIES)


class GuaranteeRow4EnforcementStatusTests(unittest.TestCase):
    """Invariant: spec 76hik-sih74 5.2 guarantee row 4's mechanisms partly run, but no descriptor field
    proves the guarantee, so an artifact reporting it as host-enforced is drift.

    Leg A (nothing proves it): each of isolated_worktree, path_policy, timeout_cancel
    is a key of UNREPRESENTED_SPEC_CAPABILITIES, is in
    ACTION_CAPABILITY_REQUIREMENTS[ACTION_EXECUTE].unrepresented, and neither it nor
    supports_<name> is in HostSandboxCapabilities fields.

    Leg B (the mechanism still runs, so the cell must not be cut down to 'absent'):
    runner_shared.resolve_isolation defaults to execute=True, review=True when no project
    config overrides it, and isolate_worktree=False sets both False; lane_containment.MAX_TURN_TIMEOUT > 0;
    and select_execution_profile('hardened', HostSandboxCapabilities()) raises HardModeUnavailableError
    because path policy is opt-in and fails closed rather than degrading.
    """

    def test_row_4_leg_a_no_descriptor_field_proves_guarantee(self):
        field_names = {f.name for f in dataclasses.fields(HostSandboxCapabilities)}
        for name in ("isolated_worktree", "path_policy", "timeout_cancel"):
            self.assertIn(name, UNREPRESENTED_SPEC_CAPABILITIES)
            self.assertIn(
                name, ACTION_CAPABILITY_REQUIREMENTS[ACTION_EXECUTE].unrepresented
            )
            self.assertNotIn(name, field_names)
            self.assertNotIn(f"supports_{name}", field_names)

    def test_row_4_leg_b_mechanisms_partly_run_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            iso_default = runner_shared.resolve_isolation(argparse.Namespace(), tmp)
            self.assertEqual(iso_default, {"execute": True, "review": True})
            iso_opt_out = runner_shared.resolve_isolation(
                argparse.Namespace(isolate_worktree=False), tmp
            )
            self.assertEqual(iso_opt_out, {"execute": False, "review": False})

        self.assertGreater(lane_containment.MAX_TURN_TIMEOUT, 0)

        with self.assertRaises(HardModeUnavailableError):
            select_execution_profile("hardened", HostSandboxCapabilities())


if __name__ == "__main__":
    unittest.main()

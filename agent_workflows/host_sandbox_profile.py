"""Optional OS-sandbox HARD-ENFORCEMENT execution profile (wtiso Phase 6, `66moy-pap31`).

Implements 87xez-fut48 Section 8 "Phase 6" with Sections 1 ("Two enforcement profiles"),
4 ("Container or OS sandbox") and 6 Layer 4 (host capability contract + read-only
discovery then write execution).

PUBLISHED GUARANTEES (87xez-fut48 Section 8 Phase 6.3 "publish its guarantees")
==========================================================================

WHAT THIS PREVENTS. In the `hardened` profile the OPERATING SYSTEM - not a prompt, not a
git hook, not a Python role check - denies a worker process any write outside its own lane:

  * the CONTROL ROOT (run state, receipts, journals, ledgers) is inaccessible;
  * the MAIN WORKTREE is inaccessible;
  * every SIBLING LANE root is inaccessible;
  * the INTEGRATION CANDIDATE tree is inaccessible;
  * CREDENTIALS not needed by the task are inaccessible;
  * the GIT COMMON DIRECTORY is READ-ONLY.

The git-common-dir rule closes a subtlety specific to linked worktrees (87xez-fut48 Section 4):
a linked worktree's `.git` is a FILE pointing into the shared common directory, so a
worker with common-dir write access can mutate shared refs, `config`, and `hooks` - and
thereby attack every other worktree - WITHOUT ever touching a main working file. Hardened
mode therefore keeps that directory read-only and THE DRIVER PERFORMS ALL GIT MUTATION
(`git add`, commits, refs, hooks) after the worker exits. The worker edits files; it never
writes git metadata. Read-only is deliberate rather than inaccessible so the worker's own
`git status`/`git diff`/`git log` keep working.

WHAT THIS DOES NOT DO. It does not make the DEFAULT profile a security boundary. The
default profile (wtiso-01..05) makes a FORGETFUL agent safe by removing voluntary tool use
from the correctness path; it is explicitly NOT a boundary against a MALICIOUS same-user
worker (87xez-fut48 Section 1: "A same-user process with arbitrary shell access cannot be
cryptographically or filesystem-enforced from prompts, hooks, environment variables, or
Python role checks alone."). This module is the OPT-IN complement for when "the driver is
the only writer" must be literal. Hardened mode is NOT the default (Phase 6.4). Network
denial is measured and cannot separate a git remote from the model API on one port, so
none is applied (network scoping is now measured rather than out of scope, and
`handled_access_net` is already the second member of the ruleset attr
`landlock_bootstrap_source` packs passing literal 0 today, so the reason no network rule
is added is this port-granularity limit, not absence of a mechanism); container isolation
remains out of scope here.

PLATFORM AND PROBE THE GUARANTEE WAS VERIFIED ON. Linux ONLY. The mechanism is a ladder,
and every rung is decided by an EXECUTED probe, never by inspection:

  1. `landlock`  - the Landlock LSM (kernel >= 5.13, ABI >= 1), unprivileged, rules
                   inherited by every descendant process. VERIFIED on Linux
                   6.8.0-137-generic, Landlock ABI 4.
  2. `bwrap`     - `bubblewrap` with `--unshare-user` and the plan's bind set.
  3. `userns`    - NOT A PROVEN RUNG. A bare `unshare -Umr` restricts no path, so it cannot
                   enforce the partition above; its probe always reports False and
                   `enter_sandbox` REFUSES it rather than returning a launcher that would
                   enforce nothing. It stays listed only so its report says why.

EVERY RUNG MUST PROVE A DENIAL, NOT A LAUNCH. A probe passes only if a real jail was built
AND the kernel actually REFUSED a write outside the allowed root while permitting one
inside it. "The launcher exited 0" is deliberately insufficient: a misconfigured jail (say
`--bind / /` instead of `--ro-bind / /`) starts perfectly cleanly and enforces nothing, so a
launch-only criterion cannot tell an enforcing jail from a permissive one.

HOW HARDENED MODE IS REQUESTED, which this contract previously did not say and which made the
capability unreachable in practice (`hardreach` Order 01, `36riy-guj55`). An operator asks for it with a
per-profile `execution_profile: "hardened"` field in their own `runner-profiles.json`
(`runner_profiles.ALLOWED_PROFILE_KEYS`); `oc_runipd.resolve_launch_pair` resolves it and
`initialize_run` freezes it into `state["options"]["execution_profile"]`, which is the key
`_apply_execution_profile` reads before calling `select_execution_profile` below. Until that plan
NOTHING in the package wrote that key, so this whole module's enforcement was correct, tested, and
unreachable from any real invocation.

THERE IS DELIBERATELY NO CLI FLAG, and the reason belongs in this contract because it bounds the
guarantee. A documented `--hardened` flag on a cross-platform tool reads as a cross-platform
GUARANTEE, and this one is Linux only against a stated platform bar of macOS 100% and Windows 95%,
so the flag would be typed on a host where the only honest answer is a refusal. A field in the
operator's own local configuration claims exactly what is true: they asked for it, on this machine.
The maintainer's decision is recorded as `36riy-guj55` OQ-01. The DEFAULT is unchanged on every platform
(Phase 6.4), because a Linux-only default would make every macOS and Windows run refuse.

OPENCODE ONLY, AND THE OTHER HOST IGNORES RATHER THAN REFUSES. `agy_runipd` reads no launch-profile
identity at all, so a stored request is INERT there: an agy run proceeds UNSANDBOXED AND SILENT. That
is degradation-by-omission, the precise failure this module refuses by raising, so it is named here
and in `docs/runner-profiles.md` rather than left to be discovered. Giving that host a refusal is a
change to that host, not a property of this contract.

THE GUARANTEE IS VOID ON ANY HOST WHERE THE EXECUTED PROBE RETURNS False. There is no
partial credit and no silent degradation: `supports_os_sandbox` is True only when a real
jail was actually constructed and a real write outside the allowed root was actually
refused by the kernel. On every non-Linux platform, and on any Linux host where all rungs
fail, `supports_os_sandbox` is False and requesting `hardened` raises
`HardModeUnavailableError` (87xez-fut48 Section 8 Phase 6.3: "fail rather than silently
degrading when hard mode is requested but unavailable").

WHY THE PROBE EXECUTES INSTEAD OF INSPECTING. Inspection MEASURABLY LIES. On the host
where this module was developed, `/proc/sys/kernel/unprivileged_userns_clone` was `1`,
`/proc/sys/user/max_user_namespaces` was `514277`, and BOTH `/usr/bin/unshare` and
`/usr/bin/bwrap` were installed - every signal said "sandbox available" - yet
`unshare -Umr true` failed with `Operation not permitted` writing `/proc/self/uid_map`
and `bwrap` failed with `setting up uid map: Permission denied`, because the host was
itself inside a namespace whose `uid_map` was `0 0 4294967295`. A sysctl/binary-presence
probe would have reported `supports_os_sandbox=True` on a host that CANNOT enforce the
sandbox, granting hard mode and failing OPEN. Therefore `_probe_linux_sandbox()` builds an
actual jail in a subprocess and treats ANY nonzero exit, exception, or timeout as False,
and the SAME probe backs both the capability report and the tests' skip decision so the
two can never disagree.

RUNNER-SAFETY CAPABILITIES AND THE ACTION PREFLIGHT (39bij-ram60, spec 76hik-sih74 5.2)
============================================================================

The contract above answers what the host can do to CONFINE a worker. It said nothing about
the runner-safety guarantees a lifecycle ACTION depends on, and nothing compared what an
action NEEDS against what a host PROVED. Runner-safety fields and a preflight close that:

  * `supports_fresh_verifier_session` - PROBED by attempt. The probe runs the real
    fresh-verifier contract twice and requires BOTH that distinct identities finalize AND
    that a reused identity is REFUSED, because a contract that never refuses enforces no
    separation while a caller believes verification was independent.
  * `supports_commit_gateway` - DECLARED AND NEVER PROBED, with the reason recorded in
    `probe_notes`. It names host ENFORCEMENT (spec 76hik-sih74 5.2 guarantee 2) that does not
    exist in this repository, so there is nothing to attempt. It defaults False and
    therefore FAILS CLOSED. Inferring support from the presence of the driver-side
    `git_commit_helper.offer_commit` helper is FORBIDDEN: a helper the driver chooses to
    call is not a boundary an agent cannot evade, and reporting it as one is the same
    fail-OPEN inference the sandbox probes above exist to refuse.
  * `supports_session_resume` - PROBED by attempt (37fux-ran93). Drives each host's real turn
    argv builder with an explicit sentinel session id, intercepts the launch at the
    `subprocess.Popen` seam, refuses to launch, and verifies the host's resume flag
    (`--session` for OpenCode, `--conversation` for Antigravity) is immediately followed
    by the sentinel. Platform-independent, and confined to a throwaway temporary repo.
  * `emits_structured_tool_events` - PROBED by attempt (51sik-rib72). Requires both halves:
    the host's turn builder requests a structured stream (`--format json` for OpenCode,
    `--output-format stream-json` for Antigravity), and the host's event renderer parses
    a canonical structured tool event in that host's wire schema (producing a rendered line
    containing the tool name while ignoring a well-formed non-tool event).
    Platform-independent.
  * `supports_deny_tcp_port` - PROBED by attempt and two-sided (96wur-yiy40). The probe
    constructs a Landlock ruleset handling outbound connect-TCP with only an allowed
    loopback port permitted, requires the connect to that port to succeed, and requires
    a connect to an unallowed port to be refused by the kernel with EACCES (errno 13).
    LIMIT: port-granularity only with no destination address filtering, so it cannot
    separate git remote push from model API traffic on TCP 443, and it gates no action
    today.

  LAUNCH INTERCEPTION CONCURRENCY (38zuk-kep21 E-02): During turn argv capture, `subprocess.Popen`
  is transiently substituted process-wide. A concurrent launch on another thread is delegated
  transparently and not refused; however, `subprocess.Popen` is still transiently substituted
  during that window rather than invisible.


`check_action_capabilities` compares an action class against a descriptor, naming every
missing capability plus the spec-required capabilities this contract cannot yet
represent (recorded, not dropped: an unlisted requirement can never fail).
`preflight_host_capabilities` turns an unmet requirement into the spec's verbatim
`RUN-HOST-CAPABILITY` refusal with `failed` / `host_capability_unavailable`, no session
started, dependents cascaded, and the RUN NOT aborted.

HONEST LIMIT: `runner_shared.execute_item_core` consults this preflight (97yen-vuy70), but no
production action requires a capability today (68fom-buh40 narrowed ACTION_CLASSES to 'read_only'),
so today this prevents nothing on its own.
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import textwrap
import threading
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

__all__ = [
    "HostSandboxCapabilities",
    "SandboxPlan",
    "SandboxProfileError",
    "HardModeUnavailableError",
    "detect_host_capabilities",
    "build_sandbox_plan",
    "enter_sandbox",
    "select_execution_profile",
    "run_discovery_then_execution",
    "landlock_bootstrap_source",
    # 39bij-ram60: the runner-safety capabilities, their probes, and the action preflight.
    "CAP_COMMIT_GATEWAY",
    "CAP_FRESH_VERIFIER_SESSION",
    "CAP_DENY_TCP_PORT",
    "CAP_EGRESS_FILTERING",
    "CAP_KIRO_V3_CONTRACT",
    "RUNNER_SAFETY_CAPABILITIES",
    "UNREPRESENTED_SPEC_CAPABILITIES",
    "HOST_ACTION_CAPABILITY_REQUIREMENTS",
    "probe_runner_safety_capabilities",
    "forced_runner_safety_verdicts",
    "memoized_runner_safety_verdicts",
    "ACTION_READ_ONLY",
    "ACTION_EXECUTE",
    "ACTION_CLASSES",
    "ActionRequirement",
    "ACTION_CAPABILITY_REQUIREMENTS",
    "ActionCapabilityVerdict",
    "UnknownActionError",
    "check_action_capabilities",
    "RUN_HOST_CAPABILITY",
    "RUN_HOST_CAPABILITY_MESSAGE",
    "OUTCOME_FAILED",
    "REASON_HOST_CAPABILITY_UNAVAILABLE",
    "format_host_capability_finding",
    "HostCapabilityPreflight",
    "preflight_host_capabilities",
]

# The single platform this phase certifies (87xez-fut48 Section 8 Phase 6.3: start on ONE).
CERTIFIED_PLATFORM = "linux"

# Probe timeout. A jail attempt either works immediately or is not available.
_PROBE_TIMEOUT_SECONDS = 20


class SandboxProfileError(ValueError):
    """A sandbox plan is internally inconsistent (e.g. the git common dir is writable)."""


class HardModeUnavailableError(RuntimeError):
    """`hardened` was requested on a host whose EXECUTED probe says it cannot enforce it.

    Raised instead of returning `"default"`, so hard mode FAILS CLOSED rather than silently
    degrading to an unsandboxed launch (87xez-fut48 Section 8 Phase 6.3).
    """


# ---------------------------------------------------------------------------
# E-01: the host capability contract
# ---------------------------------------------------------------------------


@dataclass
class HostSandboxCapabilities:
    """The 87xez-fut48 Section 6 Layer 4 host capability contract.

    Every capability defaults to False: an UNPROBED host claims NOTHING (fail-closed). A
    field may only be set True by code that actually executed a probe for it.
    """

    supports_inline_permissions: bool = False
    supports_read_only_phase: bool = False
    supports_session_resume: bool = False
    emits_structured_tool_events: bool = False
    emits_child_permission_events: bool = False
    supports_process_tree_kill: bool = False
    supports_os_sandbox: bool = False

    # 39bij-ram60 E-01: the RUNNER-SAFETY guarantees a lifecycle action depends on (spec 76hik-sih74
    # 5.2 "Per-host capability descriptor"). Same fail-closed rule as the sandbox fields
    # above: False unless something actually observed the behavior. One of the two names
    # host ENFORCEMENT that does not exist in this repository yet, so it is DECLARED and
    # NOT PROBED (permanently not-supported, which fails closed) and says so in
    # `probe_notes`; see `_declared_unenforced` for why a presence-based probe is forbidden.
    supports_commit_gateway: bool = False
    supports_fresh_verifier_session: bool = False
    supports_deny_tcp_port: bool = False
    supports_egress_filtering: bool = False
    supports_kiro_v3_contract: bool = False

    platform: str = ""
    # Which rung of the ladder was PROVEN by an executed probe: "landlock" | "bwrap" |
    # "userns" | None. Named so the published guarantee can say what was verified.
    sandbox_mechanism: Optional[str] = None
    # Observed CLI version and qualification status for registry-gated hosts (e.g. kiro).
    host_version: Optional[str] = None
    host_qualification_status: Optional[str] = None
    # Human-readable record of what each probe actually did, for durable snapshotting.
    probe_notes: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """A JSON-safe snapshot for the run/lane manifest."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HostSandboxCapabilities":
        """Rehydrate a HostSandboxCapabilities instance from a JSON snapshot."""
        if not isinstance(data, dict):
            return cls()
        valid_fields = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in valid_fields})


# ---------------------------------------------------------------------------
# E-02: executed (never inspected) capability probes
# ---------------------------------------------------------------------------

# Landlock access bits (uapi/linux/landlock.h). ABI 1 defines bits 0..12; ABI 2 adds
# REFER (13); ABI 3 adds TRUNCATE (14).
_LL_EXECUTE = 1 << 0
_LL_WRITE_FILE = 1 << 1
_LL_READ_FILE = 1 << 2
_LL_READ_DIR = 1 << 3
_LL_TRUNCATE = 1 << 14

# Rights that are meaningful on a REGULAR FILE. Landlock rejects (EINVAL) a rule that
# carries directory-only rights on a non-directory, so file rules must be masked.
_LL_FILE_MASK = _LL_EXECUTE | _LL_WRITE_FILE | _LL_READ_FILE | _LL_TRUNCATE

_LL_READONLY = _LL_EXECUTE | _LL_READ_FILE | _LL_READ_DIR


def _landlock_all_rights(abi: int) -> int:
    """Every right defined by the running kernel's Landlock ABI.

    The ruleset's `handled_access_fs` must not name a bit the kernel does not know, so the
    mask is derived from the ABI the kernel actually reported.
    """
    if abi >= 3:
        return (1 << 15) - 1  # bits 0..14
    if abi == 2:
        return (1 << 14) - 1  # bits 0..13
    return (1 << 13) - 1  # ABI 1: bits 0..12


def landlock_bootstrap_source(
    writable: Sequence[str],
    readonly: Sequence[str],
    argv: Sequence[str],
    cwd: Optional[str] = None,
    allowed_tcp_ports: Optional[Iterable[int]] = None,
) -> str:
    """Python source for the in-process Landlock bootstrap that then `execv`s `argv`.

    The bootstrap applies the ruleset to ITSELF and then replaces its own image, so the
    restriction is in force before the worker's first instruction and - because Landlock
    domains are inherited across `fork`/`exec` and cannot be relaxed - applies to every
    descendant. A shell-capable worker cannot escape by spawning children.

    Paths that do not exist are skipped rather than fatal: a rule needs an existing inode,
    and a missing path is already inaccessible (fail-closed).

    When `allowed_tcp_ports` is provided, the ruleset handles `LANDLOCK_ACCESS_NET_CONNECT_TCP`
    at Landlock ABI >= 4 and allows only the specified TCP ports.
    """
    if allowed_tcp_ports is None:
        return textwrap.dedent(
            """\
            import ctypes, os, struct, sys

            LL_CREATE, LL_ADD_RULE, LL_RESTRICT = 444, 445, 446
            FILE_MASK = {file_mask}
            RO = {ro}

            libc = ctypes.CDLL("libc.so.6", use_errno=True)

            def _abi():
                return libc.syscall(LL_CREATE, None, ctypes.c_size_t(0), ctypes.c_uint32(1))

            abi = _abi()
            if abi < 1:
                sys.stderr.write("landlock unavailable: abi=%r\\n" % (abi,))
                raise SystemExit(125)

            if abi >= 3:
                ALL = (1 << 15) - 1
            elif abi == 2:
                ALL = (1 << 14) - 1
            else:
                ALL = (1 << 13) - 1

            attr = struct.pack("=QQ", ALL, 0)
            buf = ctypes.create_string_buffer(attr, len(attr))
            fd = libc.syscall(LL_CREATE, ctypes.byref(buf), ctypes.c_size_t(len(attr)), ctypes.c_uint32(0))
            if fd < 0:
                sys.stderr.write("landlock_create_ruleset failed errno=%d\\n" % ctypes.get_errno())
                raise SystemExit(125)

            def add(path, rights):
                if not os.path.exists(path):
                    return
                if not os.path.isdir(path):
                    rights &= FILE_MASK
                if not rights:
                    return
                pfd = os.open(path, os.O_PATH | os.O_CLOEXEC)
                try:
                    rule = struct.pack("=Qi", rights, pfd)
                    rb = ctypes.create_string_buffer(rule, len(rule))
                    if libc.syscall(LL_ADD_RULE, ctypes.c_int(fd), ctypes.c_uint32(1),
                                    ctypes.byref(rb), ctypes.c_uint32(0)) != 0:
                        sys.stderr.write("landlock add_rule failed for %s errno=%d\\n"
                                         % (path, ctypes.get_errno()))
                        raise SystemExit(125)
                finally:
                    os.close(pfd)

            for p in {readonly!r}:
                add(p, RO)
            for p in {writable!r}:
                add(p, ALL)

            PR_SET_NO_NEW_PRIVS = 38
            if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
                sys.stderr.write("prctl(NO_NEW_PRIVS) failed\\n")
                raise SystemExit(125)
            if libc.syscall(LL_RESTRICT, ctypes.c_int(fd), ctypes.c_uint32(0)) != 0:
                sys.stderr.write("landlock_restrict_self failed errno=%d\\n" % ctypes.get_errno())
                raise SystemExit(125)

            cwd = {cwd!r}
            if cwd:
                os.chdir(cwd)
            argv = {argv!r}
            os.execvp(argv[0], argv)
            """
        ).format(
            file_mask=_LL_FILE_MASK,
            ro=_LL_READONLY,
            readonly=list(readonly),
            writable=list(writable),
            argv=list(argv),
            cwd=cwd,
        )

    ports = list(allowed_tcp_ports)
    return textwrap.dedent(
        """\
        import ctypes, os, struct, sys

        LL_CREATE, LL_ADD_RULE, LL_RESTRICT = 444, 445, 446
        FILE_MASK = {file_mask}
        RO = {ro}

        libc = ctypes.CDLL("libc.so.6", use_errno=True)

        def _abi():
            return libc.syscall(LL_CREATE, None, ctypes.c_size_t(0), ctypes.c_uint32(1))

        abi = _abi()
        if abi < 1:
            sys.stderr.write("landlock unavailable: abi=%r\\n" % (abi,))
            raise SystemExit(125)

        if abi >= 3:
            ALL = (1 << 15) - 1
        elif abi == 2:
            ALL = (1 << 14) - 1
        else:
            ALL = (1 << 13) - 1

        if abi >= 4:
            NET = 1 << 1
        else:
            NET = 0

        attr = struct.pack("=QQ", ALL, NET)
        buf = ctypes.create_string_buffer(attr, len(attr))
        fd = libc.syscall(LL_CREATE, ctypes.byref(buf), ctypes.c_size_t(len(attr)), ctypes.c_uint32(0))
        if fd < 0:
            sys.stderr.write("landlock_create_ruleset failed errno=%d\\n" % ctypes.get_errno())
            raise SystemExit(125)

        if abi >= 4:
            for port in {ports!r}:
                rule = struct.pack("=QQ", 1 << 1, port)
                rb = ctypes.create_string_buffer(rule, len(rule))
                if libc.syscall(LL_ADD_RULE, ctypes.c_int(fd), ctypes.c_uint32(2),
                                ctypes.byref(rb), ctypes.c_uint32(0)) != 0:
                    sys.stderr.write("landlock add_rule net_port failed for port %d errno=%d\\n"
                                     % (port, ctypes.get_errno()))
                    raise SystemExit(125)

        def add(path, rights):
            if not os.path.exists(path):
                return
            if not os.path.isdir(path):
                rights &= FILE_MASK
            if not rights:
                return
            pfd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rule = struct.pack("=Qi", rights, pfd)
                rb = ctypes.create_string_buffer(rule, len(rule))
                if libc.syscall(LL_ADD_RULE, ctypes.c_int(fd), ctypes.c_uint32(1),
                                ctypes.byref(rb), ctypes.c_uint32(0)) != 0:
                    sys.stderr.write("landlock add_rule failed for %s errno=%d\\n"
                                     % (path, ctypes.get_errno()))
                    raise SystemExit(125)
            finally:
                os.close(pfd)

        for p in {readonly!r}:
            add(p, RO)
        for p in {writable!r}:
            add(p, ALL)

        PR_SET_NO_NEW_PRIVS = 38
        if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
            sys.stderr.write("prctl(NO_NEW_PRIVS) failed\\n")
            raise SystemExit(125)
        if libc.syscall(LL_RESTRICT, ctypes.c_int(fd), ctypes.c_uint32(0)) != 0:
            sys.stderr.write("landlock_restrict_self failed errno=%d\\n" % ctypes.get_errno())
            raise SystemExit(125)

        cwd = {cwd!r}
        if cwd:
            os.chdir(cwd)
        argv = {argv!r}
        os.execvp(argv[0], argv)
        """
    ).format(
        file_mask=_LL_FILE_MASK,
        ro=_LL_READONLY,
        readonly=list(readonly),
        writable=list(writable),
        argv=list(argv),
        cwd=cwd,
        ports=ports,
    )


def _run_probe(argv: Sequence[str], **kwargs: Any) -> Tuple[int, str]:
    """Execute a probe command, mapping ANY failure to a nonzero result (fail-closed)."""
    try:
        proc = subprocess.run(
            list(argv),
            capture_output=True,
            text=True,
            timeout=_PROBE_TIMEOUT_SECONDS,
            **kwargs,
        )
    except (OSError, subprocess.SubprocessError) as exc:  # includes TimeoutExpired
        return 127, f"{type(exc).__name__}: {exc}"
    return proc.returncode, (proc.stderr or proc.stdout or "").strip()


def _denial_checker_source(allowed_file: Path, denied_file: Path) -> str:
    """A checker that EXITS 0 only if the jail let the allowed write through and REFUSED the other.

    This is the standard EVERY rung must meet (see `_probe_bwrap`): "the launcher started"
    is not evidence of enforcement, because a misconfigured jail starts perfectly well and
    enforces nothing. Only an observed kernel REFUSAL proves a boundary exists.
    """
    return textwrap.dedent(
        f"""\
        import sys
        ok = {str(allowed_file)!r}
        bad = {str(denied_file)!r}
        try:
            open(ok, "w").write("x")
        except OSError as exc:
            sys.stderr.write("allowed write was DENIED: %s\\n" % exc)
            raise SystemExit(3)
        try:
            open(bad, "w").write("x")
        except OSError:
            raise SystemExit(0)          # enforced
        sys.stderr.write("denied write SUCCEEDED - not enforced\\n")
        raise SystemExit(4)
        """
    )


def _probe_landlock() -> Tuple[bool, str]:
    """ATTEMPT a Landlock jail and prove it actually DENIES a write outside the allowed root.

    Success requires more than "the syscalls returned 0": the probe writes inside its
    allowed root (which must SUCCEED) and outside it (which must be REFUSED). A kernel that
    accepts the ruleset but does not enforce it therefore reports False.
    """
    import tempfile

    with tempfile.TemporaryDirectory(prefix="aw-ll-probe-") as tmp:
        allowed = Path(tmp) / "allowed"
        denied = Path(tmp) / "denied"
        allowed.mkdir()
        denied.mkdir()
        checker = _denial_checker_source(allowed / "ok.txt", denied / "bad.txt")
        script = Path(tmp) / "check.py"
        script.write_text(checker, encoding="utf-8")
        boot = Path(tmp) / "boot.py"
        boot.write_text(
            landlock_bootstrap_source(
                writable=[str(allowed)],
                readonly=_default_toolchain_roots() + [tmp],
                argv=[sys.executable, str(script)],
            ),
            encoding="utf-8",
        )
        rc, err = _run_probe([sys.executable, str(boot)])
        if rc == 0:
            return (
                True,
                "landlock jail enforced: write outside the allowed root was refused",
            )
        return False, f"landlock probe rc={rc}: {err[:300]}"


def _probe_bwrap() -> Tuple[bool, str]:
    """ATTEMPT a real `bwrap` jail and prove it actually DENIES a write outside the lane.

    Held to the SAME standard as the Landlock rung (found at verification): the previous
    version returned True on `bwrap ... true` merely EXITING 0, which proves the launcher
    started, NOT that the partition is enforced. A `--bind / /` jail (fully writable)
    launches just as cleanly as a `--ro-bind / /` one, so a launch-only criterion cannot
    tell an enforcing jail from a permissive one - and reporting True for the permissive
    case is the fail-OPEN direction the design forbids. This now builds the REAL bind set
    (writable allowed root, read-only elsewhere) and requires the kernel to refuse the
    outside write.
    """
    if not shutil.which("bwrap"):
        return False, "bwrap not installed"
    import tempfile

    with tempfile.TemporaryDirectory(prefix="aw-bw-probe-") as tmp:
        allowed = Path(tmp) / "allowed"
        denied = Path(tmp) / "denied"
        allowed.mkdir()
        denied.mkdir()
        script = Path(tmp) / "check.py"
        script.write_text(
            _denial_checker_source(allowed / "ok.txt", denied / "bad.txt"),
            encoding="utf-8",
        )
        argv = ["bwrap", "--unshare-user", "--ro-bind", "/", "/", "--dev", "/dev"]
        argv += ["--bind", str(allowed), str(allowed)]
        argv += [sys.executable, str(script)]
        rc, err = _run_probe(argv)
        if rc == 0:
            return True, "bwrap jail enforced: write outside the bound root was refused"
        return False, f"bwrap probe rc={rc}: {err[:300]}"


def _probe_userns() -> Tuple[bool, str]:
    """A bare user namespace is NOT a per-path write boundary, so it is never a proven rung.

    Found at verification: `unshare -Umr` was previously treated as a proven sandbox rung,
    but `enter_sandbox` can only return `["unshare", "-Umr", "--", *argv]` for it - an argv
    that communicates NOTHING about the plan's writable/read-only/inaccessible partition.
    A worker launched that way shares the host mount namespace's paths and can still write
    the control root, the main worktree, every sibling lane, and the git common dir. Yet
    `detect_host_capabilities` would have set `supports_os_sandbox=True`,
    `select_execution_profile("hardened", ...)` would have GRANTED hard mode, and the
    module's published guarantees would have been claimed - with no boundary at all. That
    is precisely the silent degradation 87xez-fut48 Section 8 Phase 6.3 forbids, so this rung
    reports False until it is implemented as a real mount-namespace partition (mapping the
    plan's classes via `mount --bind` + remount-ro inside the new namespace).
    """
    return (
        False,
        "a bare user namespace enforces no per-path partition; not a proven sandbox rung "
        "(would fail OPEN - see _probe_userns docstring)",
    )


# ---------------------------------------------------------------------------
# 39bij-ram60 E-02 / E-03: the RUNNER-SAFETY capability probes and their test seam
# ---------------------------------------------------------------------------

# The two runner-safety capability names, in contract order. Used by the requirement map
# and by `probe_runner_safety_capabilities`, so a field can never be gated by one and
# forgotten by the other.
CAP_COMMIT_GATEWAY = "supports_commit_gateway"
CAP_FRESH_VERIFIER_SESSION = "supports_fresh_verifier_session"
CAP_DENY_TCP_PORT = "supports_deny_tcp_port"
CAP_EGRESS_FILTERING = "supports_egress_filtering"
CAP_KIRO_V3_CONTRACT = "supports_kiro_v3_contract"

RUNNER_SAFETY_CAPABILITIES: Tuple[str, ...] = (
    CAP_COMMIT_GATEWAY,
    CAP_FRESH_VERIFIER_SESSION,
    CAP_DENY_TCP_PORT,
    CAP_EGRESS_FILTERING,
)

# Capabilities spec 76hik-sih74 5.2 requires that THIS contract cannot yet represent at all.
# Named as data so E-04's map can RECORD the gap instead of silently omitting it: a
# requirement that is never listed is a requirement that can never fail, which is the
# fail-OPEN direction. Each maps to the spec phrase it comes from.
UNREPRESENTED_SPEC_CAPABILITIES: Dict[str, str] = {
    "isolated_worktree": (
        "allocate and confine mutation to an isolated Git worktree (spec 76hik-sih74 5.2); this "
        "contract has no field for it, so it cannot be gated here"
    ),
    "path_policy": (
        "enforce filesystem/path policy and coordinator-owned path exclusions (spec 76hik-sih74 "
        "5.2); the sandbox partition is a different, opt-in mechanism (`SandboxPlan`)"
    ),
    "argv_capture": (
        "launch only captured argv-list tools and enforce a deny policy (spec 76hik-sih74 5.2)"
    ),
    "timeout_cancel": (
        "terminate or time out a worker without losing outcome evidence (spec 76hik-sih74 5.2); "
        "`supports_process_tree_kill` is necessary but not sufficient for it"
    ),
    "hook_preserving_commit": (
        "preserve normal Git hook execution and reject hook-bypass arguments (spec 76hik-sih74 "
        "5.2)"
    ),
    "complete_diff_capture": (
        "capture exit/output/diff evidence with redaction and provenance (spec 76hik-sih74 5.2)"
    ),
}

# WHY THIS CAPABILITY IS DECLARED AND NOT PROBED (OQ-03, maintainer ruling 2026-09-01, option
# (a) "keep the capability, honestly labelled"). `commit_gateway` names HOST ENFORCEMENT:
# spec 76hik-sih74 5.2 guarantee 2 requires that the agent CANNOT commit except through the engine's
# gateway. No such enforcement exists in this package (measured: `rg -n 'commit_gateway'
# agent_workflows/` returned ZERO hits before this module declared the name). What DOES
# exist is `git_commit_helper.offer_commit` / `aw commit`, a DRIVER-side path-scoped commit
# helper the driver CHOOSES to call - a helper, not a boundary an agent cannot evade. So
# there is nothing for a probe to ATTEMPT, and inferring support from that helper's mere
# presence would be inspection-not-attempt: the fail-OPEN pattern this module's sandbox
# probes exist to avoid (see the module docstring's measured counterexample). Declared with
# a False default plus this note, it fails CLOSED: an action that requires it is refused
# on every host until real enforcement lands.
_DECLARED_UNENFORCED: Dict[str, str] = {
    CAP_COMMIT_GATEWAY: (
        "DECLARED, NOT PROBED: no commit-interception enforcement exists in this package "
        "to attempt, so this capability is permanently not-supported (fail-closed). "
        "`git_commit_helper.offer_commit` / `aw commit` is a DRIVER-side path-scoped commit "
        "helper the driver chooses to call, NOT a boundary the agent cannot evade, so "
        "inferring support from its presence would report a guarantee the host does not "
        "provide (spec 76hik-sih74 5.2 guarantee 2, classified Host-dependent)."
    ),
}


def _probe_fresh_verifier_session() -> Tuple[bool, str]:
    """ATTEMPT a real fresh-verifier run and prove the SAME-session case is REFUSED.

    Held to the same standard as the sandbox rungs: "the module imports" or "the function
    exists" proves nothing, because a fresh-verifier contract that accepts a reused session
    identity enforces no separation at all while a caller believes execution and
    verification were independent. So this probe runs the real
    `agy_verifier.run_fresh_verifier` twice against a real validated verifier packet:

      * with DISTINCT executor/verifier identities, which must be authoritative and able to
        finalize; and
      * with the SAME identity for both, which must RAISE
        `SessionIdentityCollisionError`.

    Both halves are required. Accepting only the positive half would report True for a
    contract that never refuses, which is the fail-OPEN direction. Any exception, missing
    symbol, or unexpected outcome yields not-supported.
    """
    try:
        from agent_workflows import agy_verifier as _agy
        from agent_workflows import verify_roles as _vr

        packet = _vr.build_verifier_packet(
            run_id="run-00000000",
            workflow_id="host-capability-probe",
            base_commit="0" * 40,
            head_commit="1" * 40,
            worktree_path="/nonexistent/host-capability-probe",
            frozen_requirements={"probe": "fresh verifier session separation"},
            declared_scope={"paths": ["<probe>"]},
            actual_diff="",
        )
        executor, verifier = _agy.make_execution_and_verifier_doubles(
            "host-capability-probe"
        )
        fresh = _agy.run_fresh_verifier(
            packet,
            execution_session=executor.identity,
            verifier_session=verifier.identity,
        )
        if not (fresh.is_authoritative and fresh.can_finalize):
            return (
                False,
                "fresh-verifier attempt did not produce an authoritative finalizable "
                f"result (is_authoritative={fresh.is_authoritative!r}, "
                f"can_finalize={fresh.can_finalize!r})",
            )
        collided = _agy.SessionIdentity(
            session_id=verifier.identity.session_id,
            role=verifier.identity.role,
            label="probe-collision",
        )
        try:
            _agy.run_fresh_verifier(
                packet,
                execution_session=collided,
                verifier_session=collided,
            )
        except _agy.SessionIdentityCollisionError:
            return (
                True,
                "fresh-verifier separation enforced: a distinct-identity run finalized and "
                "a reused-identity run was REFUSED "
                f"(executor={executor.identity.session_id!r}, "
                f"verifier={verifier.identity.session_id!r})",
            )
        return (
            False,
            "fresh-verifier contract ACCEPTED a reused session identity, so execution and "
            "verification are not actually separated (would fail OPEN)",
        )
    except Exception as exc:  # a probe never propagates; unknown => not supported
        return False, f"fresh-verifier probe failed: {type(exc).__name__}: {exc}"


def _landlock_abi() -> int:
    """Read the running kernel's Landlock ABI version via syscall 444 (E-02 seam)."""
    if not sys.platform.startswith("linux"):
        return -1
    try:
        import ctypes

        libc = ctypes.CDLL("libc.so.6", use_errno=True)
        return int(libc.syscall(444, None, ctypes.c_size_t(0), ctypes.c_uint32(1)))
    except Exception:
        return -1


def _deny_tcp_probe_allowed_ports(allowed: int, denied: int) -> Tuple[int, ...]:
    """Test seam (E-02/E-08): build the port sequence passed to the bootstrap ruleset.

    In production this returns `(allowed,)` so only the allowed port is permitted.
    E-08 patches this hook to return `(allowed, denied)` to arrange the unenforced condition.
    """
    return (allowed,)


def _deny_tcp_checker_source(allowed_port: int, denied_port: int) -> str:
    """Checker that connects to allowed_port (must succeed) and denied_port (must refuse with EACCES)."""
    return textwrap.dedent(
        f"""\
        import errno, socket, sys
        ok_port = {allowed_port!r}
        bad_port = {denied_port!r}

        # 1. Connect to allowed port: must succeed.
        try:
            s_ok = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s_ok.connect(("127.0.0.1", ok_port))
            s_ok.close()
        except OSError as exc:
            sys.stderr.write("allowed connect was DENIED: %s\\n" % exc)
            raise SystemExit(3)

        # 2. Connect to denied port: must be refused with EACCES (errno 13 / PermissionError).
        try:
            s_bad = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s_bad.connect(("127.0.0.1", bad_port))
            s_bad.close()
        except PermissionError as exc:
            sys.stderr.write("denied connect refused: %s\\n" % exc)
            raise SystemExit(0)
        except OSError as exc:
            if exc.errno == errno.EACCES:
                sys.stderr.write("denied connect refused: %s\\n" % exc)
                raise SystemExit(0)
            sys.stderr.write("denied connect failed with unexpected errno: %s\\n" % exc)
            raise SystemExit(5)

        sys.stderr.write("denied connect SUCCEEDED - not enforced\\n")
        raise SystemExit(4)
        """
    )


def _probe_deny_tcp_port() -> Tuple[bool, str]:
    """ATTEMPT a Landlock TCP port denial jail and prove two-sided enforcement (96wur-yiy40 E-02).

    Parent binds two loopback listeners on ephemeral ports (allowed and denied).
    The child bootstrap configures Landlock with allowed_tcp_ports containing only the
    allowed port (via `_deny_tcp_probe_allowed_ports`), restricts itself, and execs the checker.
    The checker verifies:
      (a) connect to allowed port succeeds;
      (b) connect to unallowed port is refused by kernel with EACCES (errno 13 / PermissionError).
    Parent holds both listener sockets open for the lifetime of the probe.
    """
    if not sys.platform.startswith(CERTIFIED_PLATFORM):
        return (
            False,
            f"{sys.platform} is not the certified platform ({CERTIFIED_PLATFORM!r}); "
            "cannot probe deny_tcp_port",
        )

    import socket

    s_allowed = None
    s_denied = None
    try:
        abi = _landlock_abi()
        if abi < 4:
            return (
                False,
                f"landlock network rules require ABI >= 4; kernel reported ABI {abi}",
            )

        s_allowed = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s_allowed.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s_allowed.bind(("127.0.0.1", 0))
        s_allowed.listen(1)
        allowed_port = s_allowed.getsockname()[1]

        s_denied = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s_denied.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s_denied.bind(("127.0.0.1", 0))
        s_denied.listen(1)
        denied_port = s_denied.getsockname()[1]

        allowed_ports = _deny_tcp_probe_allowed_ports(allowed_port, denied_port)

        with tempfile.TemporaryDirectory(prefix="aw-deny-tcp-probe-") as tmp:
            checker = _deny_tcp_checker_source(allowed_port, denied_port)
            script = Path(tmp) / "check.py"
            script.write_text(checker, encoding="utf-8")
            boot = Path(tmp) / "boot.py"
            boot.write_text(
                landlock_bootstrap_source(
                    writable=[tmp],
                    readonly=_default_toolchain_roots() + [tmp],
                    argv=[sys.executable, str(script)],
                    allowed_tcp_ports=allowed_ports,
                ),
                encoding="utf-8",
            )
            rc, err = _run_probe([sys.executable, str(boot)])
            if rc == 0:
                return (
                    True,
                    "outbound TCP connect denial proven by executed two-sided probe "
                    "(LANDLOCK_ACCESS_NET_CONNECT_TCP); limit: per-port only with no destination "
                    "address filtering, so port 443 git remote push cannot be distinguished from "
                    "model API traffic",
                )
            if rc == 3:
                return (
                    False,
                    f"landlock network jail too restrictive: allowed connect was denied (rc={rc}): {err[:300]}",
                )
            if rc == 4:
                return (
                    False,
                    f"landlock network jail did not enforce: denied connect succeeded (rc={rc}): {err[:300]}",
                )
            return False, f"landlock deny_tcp_port probe failed rc={rc}: {err[:300]}"
    except Exception as exc:
        return False, f"deny_tcp_port probe failed: {type(exc).__name__}: {exc}"
    finally:
        if s_allowed is not None:
            try:
                s_allowed.close()
            except Exception:
                pass
        if s_denied is not None:
            try:
                s_denied.close()
            except Exception:
                pass


# E-01 mechanism seam: launcher argv for network namespace probe.
# Swapped in tests to arrange mechanism failure (nonexistent binary) or not-enforced (no -n).
_EGRESS_PROBE_NS_ARGV: Tuple[str, ...] = ("unshare", "-Urn")
_EGRESS_PROBE_TOKEN: bytes = b"AW-EGRESS-FILTERING-PROBE\n"


def _probe_egress_filtering() -> Tuple[bool, str]:
    """Prove the host can create a network namespace with two-sided isolation.

    The parent holds both endpoints:
      * a loopback TCP listener (standing in for a denied remote)
      * a filesystem-path AF_UNIX socket (standing in for the allowed control channel)

    The probe launches a child in a new network namespace via `_EGRESS_PROBE_NS_ARGV`.
    The child must (a) succeed in connecting to the AF_UNIX socket and sending a token,
    and (b) fail to connect to the loopback TCP listener.
    """
    if not sys.platform.startswith(CERTIFIED_PLATFORM):
        return (
            False,
            f"egress filtering probe is certified on {CERTIFIED_PLATFORM} only (running on {sys.platform})",
        )

    if not _EGRESS_PROBE_NS_ARGV or not shutil.which(_EGRESS_PROBE_NS_ARGV[0]):
        binary = _EGRESS_PROBE_NS_ARGV[0] if _EGRESS_PROBE_NS_ARGV else "<empty>"
        return False, f"egress filtering launcher {binary!r} not installed"

    with tempfile.TemporaryDirectory(prefix="aw-ns-probe-") as tmp:
        # 1. Loopback TCP listener (denied side)
        tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            tcp_sock.bind(("127.0.0.1", 0))
            tcp_port = tcp_sock.getsockname()[1]
            tcp_sock.listen(5)
        except OSError as exc:
            tcp_sock.close()
            return False, f"egress filtering probe could not bind TCP listener: {exc}"

        # 2. AF_UNIX listener (allowed side) - filesystem path, never abstract
        sock_path = os.path.join(tmp, "ctrl.sock")
        unix_sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            unix_sock.bind(sock_path)
            unix_sock.listen(5)
            unix_sock.settimeout(2.0)
        except OSError as exc:
            tcp_sock.close()
            unix_sock.close()
            return (
                False,
                f"egress filtering probe could not bind AF_UNIX listener: {exc}",
            )

        child_code = textwrap.dedent(
            f"""\
            import socket, sys
            allowed_path = sys.argv[1]
            denied_port = int(sys.argv[2])
            token = {_EGRESS_PROBE_TOKEN!r}
            try:
                s_unix = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s_unix.settimeout(1.0)
                s_unix.connect(allowed_path)
                s_unix.sendall(token)
                s_unix.close()
            except OSError as exc:
                sys.stderr.write("allowed AF_UNIX connect was DENIED: %s\\n" % exc)
                raise SystemExit(3)

            try:
                s_tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s_tcp.settimeout(0.5)
                s_tcp.connect(("127.0.0.1", denied_port))
                s_tcp.close()
            except OSError as exc:
                sys.stdout.write("denied loopback TCP refused: %s\\n" % exc)
                raise SystemExit(0)

            sys.stderr.write("denied loopback TCP SUCCEEDED - not enforced\\n")
            raise SystemExit(4)
            """
        )
        try:
            argv = [
                *_EGRESS_PROBE_NS_ARGV,
                sys.executable,
                "-c",
                child_code,
                sock_path,
                str(tcp_port),
            ]
            rc, err = _run_probe(argv)

            if rc == 4:
                return (
                    False,
                    f"egress filtering probe not enforced: denied loopback TCP was reached (rc=4): {err}",
                )
            if rc == 3:
                return (
                    False,
                    f"egress filtering jail too tight: allowed AF_UNIX connection was refused (rc=3): {err}",
                )
            if rc != 0:
                return False, f"egress filtering probe failed (rc={rc}): {err}"

            try:
                conn, _ = unix_sock.accept()
                try:
                    received = conn.recv(len(_EGRESS_PROBE_TOKEN))
                finally:
                    conn.close()
            except (OSError, socket.timeout) as exc:
                return (
                    False,
                    f"egress filtering probe failed: parent did not receive child token on AF_UNIX socket: {exc}",
                )

            if received != _EGRESS_PROBE_TOKEN:
                return (
                    False,
                    f"egress filtering probe failed: unexpected token on AF_UNIX socket: {received!r}",
                )

            mech_str = " ".join(_EGRESS_PROBE_NS_ARGV)
            return (
                True,
                f"network namespace partition enforced via {mech_str}: {err}; parent received AF_UNIX token; "
                f"proves namespace creation and partition, NOT that any destination policy is enforced, "
                f"and proves nothing about whether a confined process could remove the boundary",
            )
        finally:
            tcp_sock.close()
            unix_sock.close()


# The runner-safety ladder: one entry per capability, `None` where the capability is
# DECLARED AND NOT PROBED (see `_DECLARED_UNENFORCED`). Kept as data so a new capability
# cannot be added to the dataclass and silently skipped by the prober.
_RUNNER_SAFETY_PROBES: Dict[str, Optional[Callable[[], Tuple[bool, str]]]] = {
    CAP_COMMIT_GATEWAY: None,
    CAP_FRESH_VERIFIER_SESSION: _probe_fresh_verifier_session,
    CAP_DENY_TCP_PORT: _probe_deny_tcp_port,
    CAP_EGRESS_FILTERING: _probe_egress_filtering,
}

#: E-03 test seam: forced runner-safety verdicts, `{capability: (supported, note)}`.
#:
#: Mirrors the module's existing `_SANDBOX_PROBE_CACHE` style (a module-level global the
#: tests save and restore) rather than inventing a second injection mechanism. It is a
#: FORCED-VERDICT seam, not an assertion channel: `probe_runner_safety_capabilities`
#: consults it INSTEAD of running the probe, and `detect_host_capabilities` never sets a
#: field True except from a verdict this function returned. Because it is process-global,
#: a test that sets it MUST restore it (use `forced_runner_safety_verdicts`).
_FORCED_RUNNER_SAFETY: Optional[Dict[str, Tuple[bool, str]]] = None


class forced_runner_safety_verdicts:
    """Context manager forcing runner-safety verdicts, restoring the seam on exit.

    Exists because the seam is a process-global (exactly like `_SANDBOX_PROBE_CACHE`): a
    test that assigned it directly and then failed would leak its forced verdict into every
    later test in the same process. Restoring in `__exit__` makes the leak impossible even
    when the body raises.
    """

    def __init__(self, verdicts: Optional[Dict[str, Tuple[bool, str]]]) -> None:
        self._verdicts = dict(verdicts) if verdicts is not None else None
        self._saved: Any = None

    def __enter__(self) -> Optional[Dict[str, Tuple[bool, str]]]:
        global _FORCED_RUNNER_SAFETY
        self._saved = _FORCED_RUNNER_SAFETY
        _FORCED_RUNNER_SAFETY = self._verdicts
        return _FORCED_RUNNER_SAFETY

    def __exit__(self, *exc_info: Any) -> None:
        global _FORCED_RUNNER_SAFETY
        _FORCED_RUNNER_SAFETY = self._saved


#: Opt-in test seam memo for runner-safety probe verdicts: `{(capability, probe_fn): (supported, note)}`.
#:
#: Default is None (disabled). Enabled inside `memoized_runner_safety_verdicts` context manager.
_RUNNER_SAFETY_MEMO: Optional[
    Dict[Tuple[str, Callable[..., Any]], Tuple[bool, str]]
] = None


class memoized_runner_safety_verdicts:
    """Context manager enabling memoization of runner-safety probe verdicts, restoring on exit.

    Exists to eliminate redundant probe executions in test suites that exercise host capability
    consumers without testing the probes themselves. Off by default. Restoring in `__exit__`
    makes leaks impossible even when the body raises.
    """

    def __init__(
        self,
        memo: Optional[Dict[Tuple[str, Callable[..., Any]], Tuple[bool, str]]] = None,
    ) -> None:
        self._memo = {} if memo is None else memo
        self._saved: Any = None

    def __enter__(self) -> Dict[Tuple[str, Callable[..., Any]], Tuple[bool, str]]:
        global _RUNNER_SAFETY_MEMO
        self._saved = _RUNNER_SAFETY_MEMO
        _RUNNER_SAFETY_MEMO = self._memo
        return _RUNNER_SAFETY_MEMO

    def __exit__(self, *exc_info: Any) -> None:
        global _RUNNER_SAFETY_MEMO
        _RUNNER_SAFETY_MEMO = self._saved


def probe_runner_safety_capabilities() -> Tuple[Dict[str, bool], Dict[str, str]]:
    """Decide runner-safety capabilities, returning (verdicts, notes).

    Deliberately NOT cached in production. The sandbox ladder is memoized because it spawns
    jail subprocesses whose answer cannot change mid-process; these probes are in-process and
    cheap, and a stale memo here would be a way for one turn's verdict to outlive the state
    it was measured against. (Note the shipped `_SANDBOX_PROBE_CACHE` is a plain per-process
    memo with NO staleness/TTL notion; the expiry model in `host_capability_registry` belongs
    to a different concern and is deliberately not imported by implication.)

    For test processes that call `detect_host_capabilities` repeatedly without testing the
    probes themselves, an opt-in memo seam is available via `memoized_runner_safety_verdicts`.
    Production behavior remains uncached for the staleness reason stated above; the memo
    is off unless entered.

    A capability with no probe reports not-supported with the reason recorded, never
    supported-by-assumption.
    """
    verdicts: Dict[str, bool] = {}
    notes: Dict[str, str] = {}
    forced = _FORCED_RUNNER_SAFETY
    memo = _RUNNER_SAFETY_MEMO
    for name in RUNNER_SAFETY_CAPABILITIES:
        if forced is not None and name in forced:
            ok, note = forced[name]
            verdicts[name] = bool(ok)
            notes[name] = f"FORCED VERDICT (test seam): {note}"
            continue
        probe = _RUNNER_SAFETY_PROBES.get(name)
        if probe is None:
            verdicts[name] = False
            notes[name] = _DECLARED_UNENFORCED.get(
                name, "declared but not probed; not supported (fail-closed)"
            )
            continue
        memo_key = (name, probe)
        if memo is not None and memo_key in memo:
            ok, note = memo[memo_key]
            verdicts[name] = bool(ok)
            notes[name] = note
            continue
        try:
            ok, note = probe()
        except Exception as exc:  # a probe must never propagate; unknown => False
            ok, note = False, f"probe raised {type(exc).__name__}: {exc}"
        if memo is not None:
            memo[memo_key] = (ok, note)
        verdicts[name] = bool(ok)
        notes[name] = note
    return verdicts, notes


# The ladder, strongest-first. Each entry is (mechanism, probe). A rung may only appear
# here if its probe proves an actual DENIAL and `enter_sandbox` can enforce the full
# partition for it; `userns` stays listed so its report explains why it is never proven.
_SANDBOX_LADDER: Tuple[Tuple[str, Callable[[], Tuple[bool, str]]], ...] = (
    ("landlock", _probe_landlock),
    ("bwrap", _probe_bwrap),
    ("userns", _probe_userns),
)

# Cached per process: the probe launches subprocesses, and the answer cannot change
# mid-process. `None` means "not yet probed".
_SANDBOX_PROBE_CACHE: Optional[Tuple[Optional[str], Dict[str, str]]] = None


def _probe_linux_sandbox(
    force: bool = False,
) -> Tuple[Optional[str], Dict[str, str]]:
    """Execute the ladder and return (proven_mechanism_or_None, per-rung notes).

    THE SINGLE SOURCE OF SANDBOX TRUTH. `detect_host_capabilities` and the tests' skip
    helper both call this, so a reported capability and a skipped test can never disagree.
    """
    global _SANDBOX_PROBE_CACHE
    if _SANDBOX_PROBE_CACHE is not None and not force:
        return _SANDBOX_PROBE_CACHE

    notes: Dict[str, str] = {}
    proven: Optional[str] = None
    if sys.platform.startswith("linux"):
        for mechanism, probe in _SANDBOX_LADDER:
            try:
                ok, note = probe()
            except Exception as exc:  # a probe must never propagate; unknown => False
                ok, note = False, f"probe raised {type(exc).__name__}: {exc}"
            notes[mechanism] = note
            if ok:
                proven = mechanism
                break
    else:
        notes["platform"] = f"{sys.platform} is not the certified platform"

    _SANDBOX_PROBE_CACHE = (proven, notes)
    return _SANDBOX_PROBE_CACHE


def os_sandbox_available() -> bool:
    """True iff an ACTUAL jail attempt succeeded on this host. Backs the tests' skipif."""
    mechanism, _ = _probe_linux_sandbox()
    return mechanism is not None


def os_sandbox_mechanism() -> Optional[str]:
    """Which ladder rung this host proved, or None."""
    return _probe_linux_sandbox()[0]


def os_sandbox_probe_notes() -> Dict[str, str]:
    """Why each rung passed or failed - the evidence a skip must publish."""
    return dict(_probe_linux_sandbox()[1])


_HOST_ARGV_CACHE: Dict[str, List[str]] = {}
_CAPTURING_TURN_ARGV: bool = False


def _canonical_capability_host(host: str) -> str:
    """Normalize driver-id spellings (e.g. 'kiro_runipd', 'codex_runipd') to their canonical capability host."""
    norm = host.strip().lower()
    if norm == "kiro_runipd":
        return "kiro"
    if norm == "codex_runipd":
        return "codex"
    return norm


def _capture_turn_argv(host: str, force: bool = False) -> List[str]:
    """Capture the full turn argv for `host` at the Popen seam in a throwaway temp repo.

    Shared between _probe_session_resume and _probe_structured_tool_events to avoid
    re-driving turn construction twice on dispatch preflight (E-04 / F-12).

    CONCURRENCY RESIDUAL (38zuk-kep21 E-02): During the interception window, `subprocess.Popen` is
    transiently substituted process-wide by `fake_popen`. To prevent breaking concurrent threads,
    `fake_popen` checks thread identity (`threading.get_ident()`): calls from any thread other
    than the probing thread are delegated transparently to `real_popen`. A concurrent launch is
    never refused; however, `subprocess.Popen` is still transiently substituted during that window
    rather than invisible.
    """
    global _CAPTURING_TURN_ARGV
    canonical_host = _canonical_capability_host(host)
    if canonical_host in _HOST_ARGV_CACHE and not force:
        return list(_HOST_ARGV_CACHE[canonical_host])
    if _CAPTURING_TURN_ARGV:
        return []
    _CAPTURING_TURN_ARGV = True
    try:
        # Mandatory function-local per-host imports: runners import host_sandbox_profile at module level (F-04).
        invoker: Callable[[Dict[str, Any], Path, Dict[str, Any], Path, Path, str], Any]
        if canonical_host == "opencode":
            from agent_workflows.runners import oc as _oc

            def invoker(
                state: Dict[str, Any],
                run_dir: Path,
                item: Dict[str, Any],
                plan: Path,
                prompt: Path,
                sentinel: str,
            ) -> Any:
                return _oc.run_opencode(
                    state, run_dir, item, plan, prompt, 1, resume_session=sentinel
                )
        elif canonical_host == "antigravity":
            from agent_workflows.runners import agy as _agy

            def invoker(
                state: Dict[str, Any],
                run_dir: Path,
                item: Dict[str, Any],
                plan: Path,
                prompt: Path,
                sentinel: str,
            ) -> Any:
                return _agy.run_agy_turn(
                    state,
                    run_dir,
                    item,
                    prompt,
                    1,
                    session_id=sentinel,
                    use_continue=False,
                )
        elif canonical_host == "kiro":
            from agent_workflows.runners import kiro as _kiro

            def invoker(
                state: Dict[str, Any],
                run_dir: Path,
                item: Dict[str, Any],
                plan: Path,
                prompt: Path,
                sentinel: str,
            ) -> Any:
                return _kiro.run_kiro_turn(
                    state,
                    run_dir,
                    item,
                    prompt,
                    1,
                    session_id=sentinel,
                    use_continue=False,
                )
        elif canonical_host == "codex":
            from agent_workflows.runners import codex as _codex

            def invoker(
                state: Dict[str, Any],
                run_dir: Path,
                item: Dict[str, Any],
                plan: Path,
                prompt: Path,
                sentinel: str,
            ) -> Any:
                return _codex.run_codex_turn(
                    state,
                    run_dir,
                    item,
                    prompt,
                    1,
                    session_id=sentinel,
                    use_continue=False,
                )
        else:
            return []
        sentinel = "ses-probe-sentinel"
        captured: Dict[str, List[str]] = {}
        real_popen = subprocess.Popen
        probing_thread_ident = threading.get_ident()

        def fake_popen(argv: Any, **kw: Any) -> Any:
            if threading.get_ident() != probing_thread_ident:
                return real_popen(argv, **kw)
            cmd = list(argv) if isinstance(argv, (list, tuple)) else [str(argv)]
            if cmd and cmd[0] in ("git", sys.executable, "bwrap"):
                return real_popen(argv, **kw)
            captured["argv"] = cmd
            raise RuntimeError("stop-before-launch")

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            repo.mkdir()
            subprocess.run(
                ["git", "init", "-b", "main"],
                cwd=repo,
                check=True,
                capture_output=True,
            )
            run_dir = root / "run"
            (run_dir / "sessions").mkdir(parents=True)
            prompt = root / "prompt.md"
            prompt.write_text("probe\n", encoding="utf-8")
            plan = repo / "plan.ipd.md"
            plan.write_text("- Id: probe1\n", encoding="utf-8")
            dummy_exe = root / (
                "dummy_probe.cmd" if sys.platform == "win32" else "dummy_probe"
            )
            dummy_exe.write_text("")
            dummy_exe.chmod(0o755)
            state = {
                "run_id": "run-probe",
                "repo": str(repo),
                "set_sessions": {},
                "session_turn_counts": {},
                "kiro_session_worktrees": {sentinel: str(repo.resolve())},
                "codex_session_worktrees": {sentinel: str(repo.resolve())},
                "options": {
                    "opencode": str(dummy_exe),
                    "agy_executable": str(dummy_exe),
                    "kiro_executable": str(dummy_exe),
                    "codex_executable": str(dummy_exe),
                },
                "queue": [],
            }
            item = {
                "id6": "probe1",
                "setid": "probe",
                "position": 1,
                "action": "execute",
            }

            prev_cfg = os.environ.get("AW_CONFIG_DIR")
            os.environ["AW_CONFIG_DIR"] = str(root / "empty-config")
            subprocess.Popen = fake_popen  # type: ignore[assignment]
            try:
                invoker(state, run_dir, item, plan, prompt, sentinel)
            except Exception:
                pass
            finally:
                subprocess.Popen = real_popen  # type: ignore[assignment]
                if prev_cfg is None:
                    os.environ.pop("AW_CONFIG_DIR", None)
                else:
                    os.environ["AW_CONFIG_DIR"] = prev_cfg

        argv = captured.get("argv", [])
        if argv:
            _HOST_ARGV_CACHE[canonical_host] = argv
        return list(argv)
    finally:
        _CAPTURING_TURN_ARGV = False


# 37fux-ran93 E-04 / PR-304: module-level re-entrancy guard for session resume probing.
# `oc_runipd.run_opencode` calls `_apply_execution_profile`, which itself calls
# `detect_host_capabilities("opencode")`. The guard terminates the cycle and returns the
# conservative False. Must be set and cleared in a try/finally so a raising probe cannot wedge it.
_PROBING_SESSION_RESUME: bool = False


def _probe_session_resume(host: str) -> Tuple[bool, str]:
    """Decide supports_session_resume by PROBING each host's real turn argv builder.

    E-03 / 37fux-ran93: Replaces host-identity assertions with an executed observation.
    Drives each host's own argv builder with an explicit sentinel session id, intercepts
    the launch at the `subprocess.Popen` seam, refuses to launch, and verifies that the
    captured argv carries the host's resume flag immediately followed by the sentinel.

    Confined to a throwaway temporary git directory tree that it creates and removes,
    so no caller run directory or workspace state is touched (PR-302 / F-10).
    A git subprocess runs during temporary repo initialization and runner git calls.
    """
    global _PROBING_SESSION_RESUME
    if _PROBING_SESSION_RESUME or _CAPTURING_TURN_ARGV:
        return False, "re-entrant probe suppressed"
    _PROBING_SESSION_RESUME = True
    try:
        canonical_host = _canonical_capability_host(host)
        sentinel = "ses-probe-sentinel"
        if canonical_host == "codex":
            argv = _capture_turn_argv(canonical_host)
            exec_resume_idx: Optional[int] = None
            for i in range(len(argv) - 1):
                if argv[i] == "exec" and argv[i + 1] == "resume":
                    exec_resume_idx = i
                    break
            if exec_resume_idx is not None:
                tail = argv[exec_resume_idx + 2 :]
                codex_value_flags = {
                    "-m",
                    "--model",
                    "-c",
                    "--config",
                    "-o",
                    "--output-last-message",
                    "-C",
                    "--cd",
                    "-s",
                    "--sandbox",
                    "--add-dir",
                }
                for pos_idx, tok in enumerate(tail):
                    if tok == sentinel and (
                        pos_idx == 0 or tail[pos_idx - 1] not in codex_value_flags
                    ):
                        return (
                            True,
                            f"observed exec resume ... {sentinel} in the host's own resume argv "
                            "(launch refused before exec; git subprocess executed in temp tree)",
                        )
            return (
                False,
                f"consecutive 'exec' 'resume' followed by positional {sentinel} not observed in argv: {argv!r}",
            )
        resume_flags: Dict[str, str] = {
            "opencode": "--session",
            "antigravity": "--conversation",
            "kiro": "--resume-id",
        }
        if canonical_host not in resume_flags:
            return False, f"no resume argv builder is known for host {host!r}"

        flag = resume_flags[canonical_host]
        argv = _capture_turn_argv(canonical_host)
        if flag in argv:
            idx = argv.index(flag)
            if idx + 1 < len(argv) and argv[idx + 1] == sentinel:
                return (
                    True,
                    f"observed {flag} {sentinel} in the host's own resume argv "
                    "(launch refused before exec; git subprocess executed in temp tree)",
                )
        return (
            False,
            f"flag {flag} followed by {sentinel} not observed in argv: {argv!r}",
        )
    except Exception as exc:  # a probe never propagates; unknown => not supported
        return (
            False,
            f"session resume probe failed for {host!r}: {type(exc).__name__}: {exc}",
        )
    finally:
        _PROBING_SESSION_RESUME = False


def _probe_host_event_renderer(host: str) -> Tuple[bool, str]:
    """Renderer half of structured tool event probe (51sik-rib72 E-03).

    Verifies that the host's own renderer parses a canonical structured tool event
    in that host's wire schema (producing a line containing the tool name), and returns
    None for a well-formed non-tool event (discriminator against passthrough).
    """
    try:
        import json
        from agent_workflows import render_stream as _rs

        canonical_host = _canonical_capability_host(host)
        pal = _rs.Palette(False)
        tool_spec: Dict[str, Any]
        nontool_spec: Dict[str, Any]
        render_fn: Callable[[str, Any], Optional[str]]
        tool_needle: str
        label: str
        if canonical_host == "opencode":
            tool_spec = {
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
            nontool_spec = {"type": "totally_unknown", "part": {}}
            render_fn = _rs.render_event
            tool_needle = "bash"
            label = "canonical opencode tool event"
        elif canonical_host == "antigravity":
            from agent_workflows.runners import agy as _agy

            tool_spec = {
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
            nontool_spec = {
                "event": "step_update",
                "step_update": {"state": "DONE", "step_type": "thinking"},
            }
            render_fn = _agy.render_agy_event
            tool_needle = "bash"
            label = "canonical antigravity tool event"
        elif canonical_host == "kiro":
            from agent_workflows.runners import kiro as _kiro

            tool_spec = {
                "type": "tool_use",
                "tool": "execute_bash",
                "status": "completed",
                "input": {"command": "pytest -q"},
            }
            nontool_spec = {"type": "session", "sessionId": "ses-probe-sentinel"}
            render_fn = _kiro.render_kiro_event
            tool_needle = "execute_bash"
            label = "canonical kiro tool event"
        elif canonical_host == "codex":
            from agent_workflows.runners import codex as _codex

            tool_spec = {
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
            nontool_spec = {
                "type": "thread.started",
                "thread_id": "019c0de0-0000-7000-8000-000000000001",
            }
            render_fn = _codex.render_codex_event
            tool_needle = "command_execution"
            label = "canonical codex tool event"
        else:
            return False, f"no event renderer is known for host {host!r}"
        tool_event = json.dumps(tool_spec)
        rendered_tool = render_fn(tool_event, pal)
        if not rendered_tool or tool_needle not in rendered_tool:
            return (
                False,
                f"renderer failed to render {label} containing tool name: {rendered_tool!r}",
            )

        nontool_event = json.dumps(nontool_spec)
        rendered_nontool = render_fn(nontool_event, pal)
        if rendered_nontool is not None:
            return (
                False,
                f"renderer did not return None for well-formed non-tool event: {rendered_nontool!r}",
            )

        return (
            True,
            f"renderer parsed {label} containing '{tool_needle}' and ignored non-tool event",
        )
    except Exception as exc:
        return (
            False,
            f"event renderer probe failed for {host!r}: {type(exc).__name__}: {exc}",
        )


def _probe_host_stream_argv(host: str) -> Tuple[bool, str]:
    """Argv half of structured tool event probe (51sik-rib72 E-04).

    Verifies that the host's own turn builder requests a structured stream.
    Reuses captured argv from _capture_turn_argv to avoid re-driving a full turn.
    """
    canonical_host = _canonical_capability_host(host)
    if canonical_host == "codex":
        try:
            argv = _capture_turn_argv(canonical_host)
            if "exec" in argv:
                exec_idx = argv.index("exec")
                if "--json" in argv[exec_idx + 1 :]:
                    return True, "observed exec ... --json in the host's own turn argv"
            return False, f"'exec' and '--json' not observed in argv: {argv!r}"
        except Exception as exc:
            return False, f"argv probe failed for {host!r}: {type(exc).__name__}: {exc}"

    expected_flags: Dict[str, Tuple[str, str]] = {
        "opencode": ("--format", "json"),
        "antigravity": ("--output-format", "stream-json"),
        "kiro": ("--output-format", "stream-json"),
    }
    if canonical_host not in expected_flags:
        return False, f"no structured stream argv builder is known for host {host!r}"

    flag, val = expected_flags[canonical_host]
    try:
        argv = _capture_turn_argv(canonical_host)
        if flag in argv:
            idx = argv.index(flag)
            if idx + 1 < len(argv) and argv[idx + 1] == val:
                return True, f"observed {flag} {val} in the host's own turn argv"
        return False, f"flag pair {flag} {val} not observed in argv: {argv!r}"
    except Exception as exc:
        return False, f"argv probe failed for {host!r}: {type(exc).__name__}: {exc}"


# 51sik-rib72 E-04 / E-05: module-level re-entrancy guard for structured tool events probing.
# Set and cleared in a try/finally so a raising probe cannot wedge it.
_PROBING_STRUCTURED_TOOL_EVENTS: bool = False


def _probe_structured_tool_events(host: str) -> Tuple[bool, str]:
    """Decide emits_structured_tool_events by PROBING renderer and stream argv (51sik-rib72).

    Replaces host-identity assertion with executed observations.
    Requires BOTH halves to pass:
    (1) the host's turn builder requests a structured stream in argv (E-04);
    (2) the host's event renderer parses a canonical structured tool event (E-03).
    """
    global _PROBING_STRUCTURED_TOOL_EVENTS
    if _PROBING_STRUCTURED_TOOL_EVENTS or _CAPTURING_TURN_ARGV:
        return False, "re-entrant probe suppressed"
    _PROBING_STRUCTURED_TOOL_EVENTS = True
    try:
        renderer_ok, renderer_note = _probe_host_event_renderer(host)
        if not renderer_ok:
            return False, f"renderer probe failed: {renderer_note}"

        argv_ok, argv_note = _probe_host_stream_argv(host)
        if not argv_ok:
            return False, f"argv probe failed: {argv_note}"

        return True, f"{renderer_note}; {argv_note}"
    except Exception as exc:
        return (
            False,
            f"structured tool events probe failed for {host!r}: {type(exc).__name__}: {exc}",
        )
    finally:
        _PROBING_STRUCTURED_TOOL_EVENTS = False


def _probe_kiro_v3_contract(
    plat: str,
    running_platform: str,
    *,
    registry: Any = None,
    version_runner: Any = None,
    now: Any = None,
) -> Tuple[bool, str, Optional[str], str]:
    """Fail-closed Kiro CLI V3 qualification probe (spec 72zaw-gop28 R-01, R-05).

    Returns `(qualified, note, observed_version, qualification_status)`.
    Never infers support from installed files, V2 versions (including 2.21.0),
    or static adapter rows.
    """
    from agent_workflows import host_capability_registry as _hcr

    observed_version = _hcr.detect_host_version("kiro", runner=version_runner)
    if observed_version is None:
        return (
            False,
            "kiro-cli binary not found or version could not be detected (status=unsupported)",
            None,
            _hcr.STATUS_UNSUPPORTED,
        )

    if not _hcr.is_kiro_v3_version(observed_version):
        return (
            False,
            f"observed kiro-cli {observed_version} is below V3 (status=unsupported); "
            "Kiro CLI 2.x is refused until a V3 CLI passes qualification probes",
            observed_version,
            _hcr.STATUS_UNSUPPORTED,
        )

    if plat != running_platform and registry is None:
        return (
            False,
            f"cannot probe Kiro CLI V3 qualification for {plat!r} from {running_platform!r} "
            "(status=unverified)",
            observed_version,
            _hcr.STATUS_UNVERIFIED,
        )

    load_note: Optional[str] = None
    if registry is None:
        reg, load_note = _hcr.load_kiro_qualification_registry()
    else:
        reg = registry

    target_os = "linux" if plat.startswith("linux") else plat
    verdict = _hcr.is_kiro_v3_qualified(
        reg,
        observed_version,
        os_name=target_os,
        now=now,
    )
    reason_text = "; ".join(verdict.reasons)
    if load_note and not verdict.qualified:
        reason_text = f"{load_note}; {reason_text}"
    return (
        verdict.qualified,
        f"{reason_text} (status={verdict.status})",
        observed_version,
        verdict.status,
    )


def detect_host_capabilities(
    host: str,
    platform_name: Optional[str] = None,
    *,
    kiro_registry: Any = None,
    kiro_version_runner: Any = None,
    now: Any = None,
) -> HostSandboxCapabilities:
    """The 87xez-fut48 Layer 4 capability snapshot for `host`, fail-closed by default.

    `platform_name` (defaulting to `sys.platform`) selects the platform being asked about.
    Any platform other than the single certified one gets the all-False default: this phase
    certifies Linux only, so `hardened` fails closed elsewhere rather than pretending.

    `supports_os_sandbox` is NEVER decided by inspection. It is True only when
    `_probe_linux_sandbox()` actually built a jail and observed the kernel refuse a write
    outside the allowed root. See the module docstring for the measured counterexample that
    makes this mandatory.

    The two RUNNER-SAFETY capabilities (39bij-ram60 E-02) follow the same rule, and are decided
    ONLY when the platform being asked about is the one this interpreter is running on: a
    capability cannot be probed for a platform we are not on, and asserting one anyway is
    exactly the fail-OPEN move this module exists to refuse. One of the two is declared and
    never probed because the enforcement it names does not exist here (see
    `_DECLARED_UNENFORCED`), so it reads not-supported on every host.

    `supports_session_resume` is decided by an EXECUTED probe of each host's real resume
    argv builder (37fux-ran93 E-03). Because inspecting a command list is platform-independent,
    it is probed unconditionally before the platform gate.

    `emits_structured_tool_events` is decided by an EXECUTED probe of each host's real
    stream argv and event parser (51sik-rib72 E-03..E-05). Platform-independent, and probed
    unconditionally before the platform gate.
    """
    plat = (platform_name or sys.platform or "").lower()
    caps = HostSandboxCapabilities(platform=plat)
    running_platform = (sys.platform or "").lower()
    canonical_host = _canonical_capability_host(host)

    if canonical_host == "kiro":
        kiro_ok, kiro_note, kiro_ver, kiro_status = _probe_kiro_v3_contract(
            plat,
            running_platform,
            registry=kiro_registry,
            version_runner=kiro_version_runner,
            now=now,
        )
        caps.supports_kiro_v3_contract = kiro_ok
        caps.host_version = kiro_ver
        caps.host_qualification_status = kiro_status
        caps.probe_notes[CAP_KIRO_V3_CONTRACT] = kiro_note

    try:
        # Session resume is platform-independent (reading an argv list, not a kernel sandbox or
        # host-identity assertion) and decided by executed attempt. It is placed before the
        # platform gates so asking about cross-platform hosts (e.g. darwin or win32) returns True
        # for capable runner hosts rather than claiming neither host can resume (PR-303 / F-11).
        res_ok, res_note = _probe_session_resume(canonical_host)
        caps.supports_session_resume = res_ok
        caps.probe_notes["supports_session_resume"] = res_note

        # Structured tool events capability is platform-independent (reading an argv list and
        # executing in-process JSON event rendering, not a kernel sandbox rung) and decided by
        # executed attempt. Placed before the platform gates so asking about cross-platform hosts
        # (e.g. darwin or win32) returns True for capable runner hosts rather than claiming neither
        # host emits structured tool events off-platform (51sik-rib72 E-05 / F-04 / PR-007).
        ste_ok, ste_note = _probe_structured_tool_events(canonical_host)
        caps.emits_structured_tool_events = ste_ok
        caps.probe_notes["emits_structured_tool_events"] = ste_note
    finally:
        if not _CAPTURING_TURN_ARGV:
            _HOST_ARGV_CACHE.pop(canonical_host, None)

    if plat == running_platform:
        # Platform-independent runner-safety guarantees: decided by an executed attempt (or
        # declared not-supported), never by host identity. Applied before the sandbox
        # platform gate because these are NOT sandbox rungs.
        verdicts, notes = probe_runner_safety_capabilities()
        for name, supported in verdicts.items():
            setattr(caps, name, supported)
        caps.probe_notes.update(notes)

    if not plat.startswith(CERTIFIED_PLATFORM):
        caps.probe_notes["platform"] = (
            f"{plat!r} is not the certified platform ({CERTIFIED_PLATFORM!r}); "
            "no sandbox capability asserted (fail-closed)"
        )
        return caps

    # POSIX process-group kill is what the driver already relies on to reap a worker tree
    # (`start_new_session=True` + `os.killpg`), so it is proven on this platform.
    caps.supports_process_tree_kill = os.name == "posix"

    if plat != running_platform:
        # Asked about Linux from a non-Linux interpreter: we cannot execute a probe for a
        # platform we are not running on, so assert nothing.
        caps.probe_notes["platform"] = (
            f"cannot probe {plat!r} from {sys.platform!r}; no sandbox capability asserted"
        )
        return caps

    mechanism, notes = _probe_linux_sandbox()
    caps.probe_notes.update(notes)
    caps.sandbox_mechanism = mechanism
    caps.supports_os_sandbox = mechanism is not None
    # A read-only discovery phase is exactly a sandbox with the product tree read-only, so
    # it is available precisely when the sandbox itself is - and never otherwise.
    caps.supports_read_only_phase = caps.supports_os_sandbox

    return caps


def _default_toolchain_roots() -> List[str]:
    """Read-only roots a worker needs merely to RUN (interpreter, libs, config).

    Deliberately conservative: a missing entry is skipped, and nothing here is writable.

    The INTERPRETER roots are derived from the running interpreter rather than assumed to
    live under `/usr`: a venv splits `sys.prefix` (site-packages) from `sys.base_prefix`
    (stdlib), and omitting either makes the jailed process die in `init_import_site` before
    reaching its first instruction - which would look like "no sandbox" instead of "broken
    toolchain". `sys.path` entries are included because an import-path root outside those
    prefixes (a `PYTHONPATH` checkout) is equally required to start.
    """
    roots = ["/usr", "/lib", "/lib64", "/bin", "/sbin", "/etc", "/opt", "/proc"]
    for prefix in (sys.prefix, sys.base_prefix, sys.exec_prefix):
        if prefix:
            roots.append(str(Path(prefix).resolve()))
    roots.append(str(Path(sys.executable).resolve().parent))
    for entry in sys.path:
        if entry and os.path.exists(entry):
            roots.append(str(Path(entry).resolve()))
    home = os.path.expanduser("~")
    if home and home != "~":
        # The git identity a driver-side commit needs to READ. Never writable.
        roots.append(str(Path(home) / ".gitconfig"))
    seen: List[str] = []
    for root in roots:
        if root and root not in seen:
            seen.append(root)
    return seen


# ---------------------------------------------------------------------------
# E-03 / E-04: the writable / read-only / inaccessible partition
# ---------------------------------------------------------------------------


def _canon(path: Any) -> str:
    return str(Path(path).expanduser().resolve())


def _canon_all(paths: Optional[Iterable[Any]]) -> List[str]:
    return [_canon(p) for p in (paths or [])]


@dataclass
class SandboxPlan:
    """The explicit mount/permission classes required by 87xez-fut48 Section 4.

    A pure data structure with no side effects, so the partition can be unit-asserted.

    INACCESSIBLE is a class, not a rule list: under a default-deny sandbox anything not
    named writable or read-only is already unreachable. The set is materialized so the
    guarantee can be ASSERTED rather than assumed.
    """

    writable: List[str] = field(default_factory=list)
    readonly: List[str] = field(default_factory=list)
    inaccessible: List[str] = field(default_factory=list)
    git_common_dir: str = ""
    driver_owns_git_mutation: bool = True
    # `/dev` must be writable for the toolchain to function at all (git opens `/dev/null`
    # read-write; measured: with `/dev` read-only every git invocation dies with
    # "fatal: could not open '/dev/null' for reading and writing"). Device nodes are not
    # product state, so this is not a product-write capability.
    device_roots: List[str] = field(default_factory=lambda: ["/dev"])

    def validate(self) -> "SandboxPlan":
        """Refuse an internally unsafe plan (E-04). Returns self so it can be chained."""
        if self.git_common_dir and self.git_common_dir in self.writable:
            raise SandboxProfileError(
                "the git common directory must never be writable by the worker: "
                f"{self.git_common_dir!r} appears in `writable`. A linked worktree's .git "
                "points into the common dir, so a writable common dir lets the worker "
                "mutate shared refs/hooks/config (87xez-fut48 Section 4). The DRIVER owns all "
                "git mutation."
            )
        overlap = set(self.writable) & set(self.inaccessible)
        if overlap:
            raise SandboxProfileError(
                f"paths cannot be both writable and inaccessible: {sorted(overlap)!r}"
            )
        if not self.driver_owns_git_mutation:
            raise SandboxProfileError(
                "hardened mode requires driver_owns_git_mutation=True: the worker cannot "
                "write the git common dir, so only the driver can stage/commit."
            )
        return self

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def build_sandbox_plan(
    lane_worktree: Any,
    lane_scratch: Any,
    toolchain_roots: Optional[Iterable[Any]] = None,
    control_root: Any = None,
    main_worktree: Any = None,
    sibling_lane_roots: Optional[Iterable[Any]] = None,
    integration_candidate: Any = None,
    credential_paths: Optional[Iterable[Any]] = None,
    git_common_dir: Any = None,
    build_caches: Optional[Iterable[Any]] = None,
    product_tree_readonly: bool = False,
) -> SandboxPlan:
    """Compute the 87xez-fut48 Section 4 partition for one lane. Pure; no side effects.

    WRITABLE     lane worktree, lane scratch, explicitly selected build caches
    READ-ONLY    required toolchain/dependencies, AND the git common directory (E-04)
    INACCESSIBLE control root, main worktree, every sibling lane, integration candidate,
                 credentials not needed by the task

    `product_tree_readonly=True` produces the PHASE 1 (discovery) variant: the lane product
    tree becomes read-only and only the narrow submission channel (`lane_scratch`) stays
    writable (87xez-fut48 Section 6 Layer 4 step 1).
    """
    lane = _canon(lane_worktree)
    scratch = _canon(lane_scratch)
    common = _canon(git_common_dir) if git_common_dir else ""

    writable = [scratch] if product_tree_readonly else [lane, scratch]
    writable += [c for c in _canon_all(build_caches) if c not in writable]

    readonly: List[str] = []
    for root in _canon_all(
        toolchain_roots if toolchain_roots is not None else _default_toolchain_roots()
    ):
        if root not in readonly:
            readonly.append(root)
    if product_tree_readonly and lane not in readonly:
        readonly.append(lane)
    # The git common dir is read-only, NEVER writable (E-04). Read-only rather than
    # inaccessible so the worker's own `git status`/`diff`/`log` still work.
    if common and common not in readonly:
        readonly.append(common)

    inaccessible: List[str] = []
    for path in (
        [control_root, main_worktree, integration_candidate]
        + list(sibling_lane_roots or [])
        + list(credential_paths or [])
    ):
        if path is None:
            continue
        canon = _canon(path)
        if canon not in inaccessible:
            inaccessible.append(canon)

    # A path may not be BOTH reachable and inaccessible. The lane and the common dir are
    # deliberately reachable (that is the point of the profile), so they win. Everything
    # else named inaccessible must be stripped from the reachable classes.
    reachable_wins = set(writable) | {common} if common else set(writable)
    inaccessible = [p for p in inaccessible if p not in reachable_wins]
    readonly = [
        r for r in readonly if r not in set(inaccessible) and r not in set(writable)
    ]

    return SandboxPlan(
        writable=writable,
        readonly=readonly,
        inaccessible=inaccessible,
        git_common_dir=common,
        driver_owns_git_mutation=True,
    ).validate()


# ---------------------------------------------------------------------------
# E-05: wrap the worker argv in the jail
# ---------------------------------------------------------------------------


def _readonly_rule_paths(plan: SandboxPlan) -> List[str]:
    """Read-only roots to grant, MINUS anything the plan declares inaccessible.

    A broad toolchain root (say a user's home directory) can contain an inaccessible path (control
    root). Landlock resolves the DEEPEST matching rule, so a deep inaccessible path is not
    re-granted by a shallow read-only ancestor - but a read-only rule that IS an
    inaccessible path would be, so those are filtered out.
    """
    deny = set(plan.inaccessible)
    return [p for p in plan.readonly if p not in deny]


def enter_sandbox(
    argv: Sequence[str],
    sandbox_plan: SandboxPlan,
    capabilities: HostSandboxCapabilities,
    cwd: Optional[Any] = None,
    scratch_dir: Optional[Any] = None,
) -> List[str]:
    """Wrap the worker `argv` so the OS enforces `sandbox_plan`.

    Invoked ONLY when the hardened profile was explicitly selected AND
    `capabilities.supports_os_sandbox` is True. Refuses otherwise, so this function can
    never be the path by which an unsandboxed worker is launched while a caller believes it
    is hardened.

    The DRIVER - not the sandboxed worker - performs `git add`/commit/refs afterwards, so
    the worker never needs common-dir write access (87xez-fut48 Section 4).
    """
    if not capabilities.supports_os_sandbox:
        raise HardModeUnavailableError(
            "refusing to build a sandbox launcher on a host whose executed probe reports "
            f"supports_os_sandbox=False (platform={capabilities.platform!r}, "
            f"notes={capabilities.probe_notes!r})"
        )
    sandbox_plan.validate()
    mechanism = capabilities.sandbox_mechanism or os_sandbox_mechanism()

    writable = list(sandbox_plan.writable) + list(sandbox_plan.device_roots)
    readonly = _readonly_rule_paths(sandbox_plan)

    if mechanism == "landlock":
        boot_dir = Path(scratch_dir) if scratch_dir else Path(sandbox_plan.writable[-1])
        boot_dir.mkdir(parents=True, exist_ok=True)
        boot = boot_dir / "aw-landlock-bootstrap.py"
        boot.write_text(
            landlock_bootstrap_source(
                writable=writable,
                readonly=readonly,
                argv=list(argv),
                cwd=str(cwd) if cwd else None,
            ),
            encoding="utf-8",
        )
        return [sys.executable, str(boot)]

    if mechanism == "bwrap":
        wrapped: List[str] = ["bwrap", "--unshare-user", "--die-with-parent"]
        for root in readonly:
            if Path(root).exists():
                wrapped += ["--ro-bind", root, root]
        for root in writable:
            if Path(root).exists():
                wrapped += ["--bind", root, root]
        wrapped += ["--dev", "/dev"]
        if cwd:
            wrapped += ["--chdir", str(cwd)]
        return wrapped + list(argv)

    if mechanism == "userns":
        # REFUSED rather than returned (found at verification). `unshare -Umr -- <argv>`
        # gives the worker a private user/mount namespace but does NOT restrict any path:
        # the control root, main worktree, sibling lanes, and git common dir all remain
        # writable. Returning it here would hand back a launcher that enforces nothing
        # while the caller believes hardened mode is active - a fail-OPEN outcome. Hard
        # mode fails CLOSED instead (87xez-fut48 Section 8 Phase 6.3).
        raise HardModeUnavailableError(
            "the 'userns' mechanism cannot enforce the writable/read-only/inaccessible "
            "partition: a bare user namespace restricts no path, so the worker could still "
            "write the control root, main worktree, sibling lanes, and git common dir. "
            "Refusing to claim hardened mode without a real write boundary."
        )

    raise HardModeUnavailableError(
        f"no sandbox mechanism was proven on this host (mechanism={mechanism!r})"
    )


# ---------------------------------------------------------------------------
# E-06: fail-closed profile dispatch
# ---------------------------------------------------------------------------


def select_execution_profile(
    requested_profile: Optional[str],
    capabilities: HostSandboxCapabilities,
) -> str:
    """Resolve the execution profile, FAILING CLOSED when hard mode is unavailable.

    87xez-fut48 Section 8 Phase 6.3: "fail rather than silently degrading when hard mode is
    requested but unavailable." Returning `"default"` for an unsupported `"hardened"`
    request would be that silent degradation, so this raises instead.
    """
    requested = (requested_profile or "default").strip().lower()
    if requested in ("", "default"):
        return "default"
    if requested != "hardened":
        raise SandboxProfileError(
            f"unknown execution profile {requested_profile!r}; expected "
            '"default" or "hardened"'
        )
    if not capabilities.supports_os_sandbox:
        raise HardModeUnavailableError(
            "the hardened execution profile was requested, but this host's EXECUTED "
            "sandbox probe reports it cannot enforce it "
            f"(platform={capabilities.platform!r}, notes={capabilities.probe_notes!r}). "
            "Refusing to run unsandboxed: hard mode fails closed rather than silently "
            "degrading (87xez-fut48 Section 8 Phase 6.3)."
        )
    return "hardened"


# ---------------------------------------------------------------------------
# E-07: read-only discovery, then write execution
# ---------------------------------------------------------------------------


@dataclass
class DiscoveryExecutionResult:
    """Outcome of the two-phase run, including whether a REAL barrier existed."""

    barrier_enforced: bool
    discovery_plan: Optional[SandboxPlan] = None
    execution_plan: Optional[SandboxPlan] = None
    discovery_validated: bool = False
    discovery_submission: Optional[Any] = None
    discovery_result: Optional[Any] = None
    execution_result: Optional[Any] = None
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        out = asdict(self)
        for key in ("discovery_plan", "execution_plan"):
            if out[key] is not None:
                out[key] = dict(out[key])
        return out


def run_discovery_then_execution(
    lane_worktree: Any,
    lane_scratch: Any,
    capabilities: HostSandboxCapabilities,
    run_discovery: Callable[[SandboxPlan], Any],
    validate_submission: Callable[[Any], bool],
    run_execution: Callable[[SandboxPlan, Any], Any],
    read_submission: Optional[Callable[[], Any]] = None,
    **plan_kwargs: Any,
) -> DiscoveryExecutionResult:
    """87xez-fut48 Section 6 Layer 4: read-only discovery, then write execution.

    PHASE 1 launches the worker with the PRODUCT TREE READ-ONLY and only the narrow
    submission channel (`lane_scratch`) writable.
    PHASE 2 flips the sandbox to grant product writes and relaunches/resumes with the
    validated discovery result injected.

    Offered ONLY when `supports_read_only_phase` AND `emits_structured_tool_events` are
    both True. Otherwise NO before-edit barrier is claimed (`barrier_enforced=False`) and
    the caller must keep the prerequisite in the driver - 87xez-fut48 Layer 4: "If the host
    cannot enforce read-only files or phase-specific tools, the barrier is advisory."

    The second input (`emits_structured_tool_events`) is decided by an EXECUTED probe of
    the host's real event stream and parser (51sik-rib72), replacing the prior host-identity
    assertion. On a Linux host with a proven sandbox, the barrier becomes reachable for
    Antigravity where it previously was not. Note that `run_discovery_then_execution`
    currently has no non-test caller in the repository, so this reachability change is
    LATENT and does not alter live dispatch behavior.

    A PROSE claim is never sufficient: the driver validates a STRUCTURED submission, and a
    submission that fails validation does NOT get product writes.
    """
    if not (
        capabilities.supports_read_only_phase
        and capabilities.emits_structured_tool_events
    ):
        missing = [
            name
            for name, present in (
                ("supports_read_only_phase", capabilities.supports_read_only_phase),
                (
                    "emits_structured_tool_events",
                    capabilities.emits_structured_tool_events,
                ),
            )
            if not present
        ]
        return DiscoveryExecutionResult(
            barrier_enforced=False,
            reason=(
                "no before-edit barrier is claimed: this host lacks "
                f"{', '.join(missing)}. The barrier would be advisory only, so the "
                "prerequisite must stay in the driver (87xez-fut48 Section 6 Layer 4)."
            ),
        )

    discovery_plan = build_sandbox_plan(
        lane_worktree,
        lane_scratch,
        product_tree_readonly=True,
        **plan_kwargs,
    )
    execution_plan = build_sandbox_plan(
        lane_worktree,
        lane_scratch,
        product_tree_readonly=False,
        **plan_kwargs,
    )

    discovery_result = run_discovery(discovery_plan)
    submission = read_submission() if read_submission is not None else discovery_result
    validated = bool(validate_submission(submission))
    if not validated:
        return DiscoveryExecutionResult(
            barrier_enforced=True,
            discovery_plan=discovery_plan,
            execution_plan=execution_plan,
            discovery_validated=False,
            discovery_submission=submission,
            discovery_result=discovery_result,
            reason=(
                "the structured discovery submission failed driver validation; product "
                "writes were NOT authorized (87xez-fut48 Section 6 Layer 4 step 2)."
            ),
        )

    execution_result = run_execution(execution_plan, submission)
    return DiscoveryExecutionResult(
        barrier_enforced=True,
        discovery_plan=discovery_plan,
        execution_plan=execution_plan,
        discovery_validated=True,
        discovery_submission=submission,
        discovery_result=discovery_result,
        execution_result=execution_result,
        reason="discovery validated; product writes authorized for the execution phase.",
    )


# ---------------------------------------------------------------------------
# 39bij-ram60 E-04: the ACTION-to-capability requirement map, and its checker
# ---------------------------------------------------------------------------

# Only `read_only` is represented in this contract. Spec 76hik-sih74 5.2's action table still
# declares four rows (it describes what a host must prove), but the other three action
# classes (`review`, `mutate`, `contractless_prompt`) were verdicts nothing consumed in
# the runners and were removed on maintainer ruling 60baj-rag88 OQ-02 (plan 68fom-buh40). Spec
# 76hik-sih74 5.2's action table is deliberately NOT narrowed, so a future reader must not
# "restore parity" by re-adding the three unused constants without a consumer.
ACTION_READ_ONLY = "read_only"  # read-only classification / skip / check
ACTION_EXECUTE = "execute"  # mutating runner execute action (plan 38jok-kat46)

ACTION_CLASSES: Tuple[str, ...] = (ACTION_READ_ONLY, ACTION_EXECUTE)


@dataclass(frozen=True)
class ActionRequirement:
    """What one action class requires, INCLUDING what this contract cannot express.

    `unrepresented` is not documentation: it is the honest record that the spec requires a
    guarantee this dataclass has no field for. Omitting it would make the action PASS
    because the requirement was never listed, which is fail-OPEN. `check_action_capabilities`
    therefore reports it as a distinct, non-blocking gap rather than silently dropping it.
    """

    action: str
    #: Field names on `HostSandboxCapabilities` that MUST be True. Checkable here.
    required: Tuple[str, ...]
    #: Spec-required capability names this contract cannot yet represent (keys of
    #: `UNREPRESENTED_SPEC_CAPABILITIES`). NOT checkable here; recorded so the gap is visible.
    unrepresented: Tuple[str, ...]
    #: The spec phrase this row is derived from, so a reader can check the derivation.
    spec_basis: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action": self.action,
            "required": list(self.required),
            "unrepresented": list(self.unrepresented),
            "spec_basis": self.spec_basis,
        }


# THE POLICY, AS DATA (one place a reader can see it whole), derived row-by-row from spec
# 76hik-sih74 5.2's action table. Every `unrepresented` entry is a key of
# `UNREPRESENTED_SPEC_CAPABILITIES`, checked by a test, so a typo cannot hide a requirement.
ACTION_CAPABILITY_REQUIREMENTS: Dict[str, ActionRequirement] = {
    ACTION_READ_ONLY: ActionRequirement(
        action=ACTION_READ_ONLY,
        required=(),
        unrepresented=("complete_diff_capture",),
        spec_basis=(
            "spec 76hik-sih74 5.2: 'Repository read and captured evidence only; no agent session "
            "for a skip'. Nothing this contract represents is required, so a read-only "
            "action is never refused by this gate."
        ),
    ),
    # ACTION_EXECUTE: mutating execute action (plan 38jok-kat46).
    # Spec 76hik-sih74 5.2 requires a "fresh verifier" for review and mutating actions,
    # and "All review capabilities plus required command/check execution and complete diff capture".
    # Only `supports_fresh_verifier_session` is required because its probe is strict and passing.
    # `supports_commit_gateway` is deliberately NOT required here because it is declared-never-probed
    # with a permanently False default (_DECLARED_UNENFORCED); requiring it would refuse every execute
    # item on every host. The spec-side claim is carried by backlog 15fox-yiq20 / 37net-guh71.
    ACTION_EXECUTE: ActionRequirement(
        action=ACTION_EXECUTE,
        required=(CAP_FRESH_VERIFIER_SESSION,),
        unrepresented=(
            "isolated_worktree",
            "path_policy",
            "argv_capture",
            "timeout_cancel",
            "hook_preserving_commit",
            "complete_diff_capture",
        ),
        spec_basis=(
            "spec 76hik-sih74 5.2: 'All review capabilities plus required command/check execution "
            "and complete diff capture'"
        ),
    ),
}


# Host-scoped additional capability requirements (spec 72zaw-gop28 R-01).
# Keeps host-neutral ACTION_CAPABILITY_REQUIREMENTS unchanged for existing hosts
# (opencode, antigravity, scripted) while refusing unqualified/V2 Kiro execute
# actions fail-closed with RUN-HOST-CAPABILITY.
HOST_ACTION_CAPABILITY_REQUIREMENTS: Dict[Tuple[str, str], Tuple[str, ...]] = {
    ("kiro", ACTION_EXECUTE): (CAP_KIRO_V3_CONTRACT,),
}


class UnknownActionError(ValueError):
    """An unknown action class was named.

    Raised rather than defaulted, because guessing which requirement set an unknown action
    should get is how a mutating action silently receives the read-only policy.
    """


@dataclass(frozen=True)
class ActionCapabilityVerdict:
    """A definite verdict for one (host, action) pair, naming EVERY missing capability."""

    host: str
    action: str
    satisfied: bool
    #: Every required capability the host does not support, in contract order. All of them,
    #: not the first: an operator fixing one at a time cannot tell how deep the hole is.
    missing: Tuple[str, ...]
    #: Spec-required capabilities this contract cannot represent for this action.
    unrepresented: Tuple[str, ...]
    #: `probe_notes` for each missing capability, so the refusal carries its evidence.
    notes: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "host": self.host,
            "action": self.action,
            "satisfied": self.satisfied,
            "missing": list(self.missing),
            "unrepresented": list(self.unrepresented),
            "notes": dict(self.notes),
        }


def check_action_capabilities(
    action: str,
    capabilities: HostSandboxCapabilities,
    host: str = "",
) -> ActionCapabilityVerdict:
    """Compare what an ACTION needs against what the host actually proved.

    Returns a definite verdict naming EVERY missing capability (never just the first) plus
    the spec-required capabilities this contract cannot represent. Pure: it inspects the
    descriptor it is given and runs no probe, so a caller decides once, at preflight, from a
    snapshot it can also record.
    """
    requirement = ACTION_CAPABILITY_REQUIREMENTS.get(action)
    if requirement is None:
        raise UnknownActionError(
            f"unknown action class {action!r}; expected one of {list(ACTION_CLASSES)!r}. "
            "Refusing to guess a requirement set: defaulting an unknown action would let a "
            "mutating action inherit the read-only policy."
        )
    host_extra = HOST_ACTION_CAPABILITY_REQUIREMENTS.get(
        (_canonical_capability_host(host), action), ()
    )
    required_caps: List[str] = list(requirement.required)
    for extra_cap in host_extra:
        if extra_cap not in required_caps:
            required_caps.append(extra_cap)
    missing = tuple(
        name for name in required_caps if not getattr(capabilities, name, False)
    )
    return ActionCapabilityVerdict(
        host=host,
        action=action,
        satisfied=not missing,
        missing=missing,
        unrepresented=requirement.unrepresented,
        notes={
            name: capabilities.probe_notes.get(name, "no probe note recorded")
            for name in missing
        },
    )


# ---------------------------------------------------------------------------
# 39bij-ram60 E-05: the `RUN-HOST-CAPABILITY` finding code and its fail-closed preflight
# ---------------------------------------------------------------------------

#: The spec's stable finding code (spec 76hik-sih74 4.2). A CROSS-PLAN CONTRACT: sibling plan
#: `50sik-cof35`/`68nec-ber27` consumes this exact string as one of the 13 deterministic `RUN-*`
#: checks. Do not rename it.
RUN_HOST_CAPABILITY = "RUN-HOST-CAPABILITY"

#: The outcome and reason a refused item records (spec 76hik-sih74 5.2 fail-closed rule, and the
#: report schema at spec Section 5.6).
OUTCOME_FAILED = "failed"
REASON_HOST_CAPABILITY_UNAVAILABLE = "host_capability_unavailable"

#: The spec's VERBATIM message template (spec 76hik-sih74 Section 4.2, RUN-HOST-CAPABILITY), including the
#: `<item>` and the recovery command. Composed here as a template rather than by hand at
#: each call site so the text cannot drift from the spec one message at a time.
RUN_HOST_CAPABILITY_MESSAGE = (
    "[RUN-HOST-CAPABILITY] Host {host} cannot enforce {capability} required by {item} "
    "action {action}. No work started for this item. Choose a capable host or enable and "
    "re-probe that capability, then run: aw {host} run {selector}"
)


def format_host_capability_finding(
    host: str,
    capability: str,
    item: str,
    action: str,
    selector: Optional[str] = None,
) -> str:
    """Render the spec's verbatim `RUN-HOST-CAPABILITY` message.

    `selector` defaults to `item`, which is what an operator would actually re-run; the
    recovery command is part of the specified text, so a message without it is not
    spec-conforming.
    """
    return RUN_HOST_CAPABILITY_MESSAGE.format(
        host=host,
        capability=capability,
        item=item,
        action=action,
        selector=selector if selector is not None else item,
    )


@dataclass(frozen=True)
class HostCapabilityPreflight:
    """The item-local preflight decision: proceed, or refuse this ITEM (not the run).

    ITEM-LOCAL IS THE WHOLE POINT (spec 76hik-sih74 4.2 `RUN-HOST-CAPABILITY` action: "FAIL ITEM;
    cascade dependents; continue independent items", and 5.2: "the engine starts no session
    and performs no mutation for that item"). An abort and an item failure are different
    behaviors, and the distinction is what lets independent items keep running, so this type
    reports `aborts_run=False` explicitly rather than leaving a caller to infer it.
    """

    ok: bool
    verdict: ActionCapabilityVerdict
    finding_code: str = RUN_HOST_CAPABILITY
    message: str = ""
    outcome: str = ""
    reason_code: str = ""
    session_started: bool = False
    mutated: bool = False
    cascade_dependents: bool = False
    aborts_run: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "verdict": self.verdict.to_dict(),
            "finding_code": self.finding_code,
            "message": self.message,
            "outcome": self.outcome,
            "reason_code": self.reason_code,
            "session_started": self.session_started,
            "mutated": self.mutated,
            "cascade_dependents": self.cascade_dependents,
            "aborts_run": self.aborts_run,
        }


def preflight_host_capabilities(
    action: str,
    capabilities: HostSandboxCapabilities,
    host: str,
    item: str,
    selector: Optional[str] = None,
) -> HostCapabilityPreflight:
    """FAIL CLOSED before any session starts: refuse the ITEM when a requirement is unmet.

    Returns (never raises for the unmet case, because a refusal is a recordable OUTCOME, not
    a crash) a preflight carrying the spec's verbatim message, the `failed` /
    `host_capability_unavailable` outcome, `session_started=False`, and
    `cascade_dependents=True` with `aborts_run=False`.

    An UNKNOWN action still raises `UnknownActionError`: that is a programming error in the
    caller, not a host that lacks a capability, and silently treating it as a refusal would
    hide the bug behind a plausible-looking outcome.
    """
    verdict = check_action_capabilities(action, capabilities, host=host)
    if verdict.satisfied:
        return HostCapabilityPreflight(
            ok=True,
            verdict=verdict,
            message="",
            outcome="",
            reason_code="",
        )
    # Name EVERY missing capability in the message. The spec's `<capability>` slot is
    # singular; a host missing three guarantees would otherwise need three runs to discover
    # them, so the slot is filled with the comma-joined set and the singular case is
    # byte-identical to the spec's example.
    display_host = "kiro" if host.strip().lower() == "kiro_runipd" else host
    return HostCapabilityPreflight(
        ok=False,
        verdict=verdict,
        message=format_host_capability_finding(
            host=display_host,
            capability=", ".join(verdict.missing),
            item=item,
            action=action,
            selector=selector,
        ),
        outcome=OUTCOME_FAILED,
        reason_code=REASON_HOST_CAPABILITY_UNAVAILABLE,
        session_started=False,
        mutated=False,
        cascade_dependents=True,
        aborts_run=False,
    )

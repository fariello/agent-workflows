"""Read-only inspection verbs over the host capability contract (hostcap-01 `39bij-ram60` E-06).

WHAT THIS IS FOR. `host_sandbox_profile` decides, by EXECUTED probe, what a host can actually
guarantee, and `preflight_host_capabilities` refuses an action whose requirements a host does
not meet. Both were invisible from the command line: an operator told "this host cannot enforce
X" had no way to ask the host what it CAN enforce, or which actions that permits. These two
verbs answer exactly that and nothing else.

WHY A SEPARATE MODULE. `cli.py` owns registration and dispatch only, matching the owner-verb
shape `reviews`/`specs`/`backlog`/`research` already use: a module with `run_*` entry points
that `cli.py` calls. `host` is a NEW CLI namespace, so this module brings it into existence.

STRICTLY READ-ONLY, WITH ONE HONEST CAVEAT. Nothing here writes, moves, or mutates a
repository file; there is no `--apply` because there is nothing to apply. The caveat is that
`host probe` EXECUTES probes, and the sandbox probe deliberately builds a real jail in a
temporary directory (see `host_sandbox_profile._probe_landlock`) which it removes. So the verb
is read-only with respect to the REPOSITORY, not side-effect-free with respect to the process;
saying "read-only" without that distinction would overclaim.

HONEST LIMIT ON WHAT `capabilities` PROVES. It reports what the CONTRACT says, and the contract
records one capability that is DECLARED AND NEVER PROBED because the enforcement it names
does not exist in this repository yet. That reads not-supported on every host, and no action
gates on it today. That is fail-closed and correct, and this verb prints the recorded
reason rather than presenting the status as a host defect.
"""

from __future__ import annotations

import sys
from typing import Any, Dict, List

from agent_workflows import host_sandbox_profile as hsp

#: Hosts these verbs will report on when no host is named. Deliberately the runner hosts
#: this repository drives (plus the scripted control), not `host_adapters.ALL_ADAPTER_HOSTS`:
#: a capability report for an unimplemented adapter would be noise. Kiro reports its real
#: registry-backed qualification state honestly (refusing unqualified or V2 installations).
DEFAULT_HOSTS = ("opencode", "antigravity", "kiro", "codex", "scripted")


def _capability_rows(caps: hsp.HostSandboxCapabilities) -> List[Dict[str, Any]]:
    """Every boolean capability field with its verdict and recorded probe note.

    Derived by INTROSPECTING the dataclass rather than from a hand-written name list, so a
    field added to the contract cannot silently vanish from the report (the shipped
    `CONTRACT_FIELDS` tuple in the tests is a literal list, and that is exactly how three
    fields once became structurally invisible to a guarantee that appeared to cover them).
    """
    snap = caps.to_dict()
    rows: List[Dict[str, Any]] = []
    for name, value in snap.items():
        if not isinstance(value, bool):
            continue
        rows.append(
            {
                "capability": name,
                "supported": value,
                "runner_safety": name in hsp.RUNNER_SAFETY_CAPABILITIES,
                "note": caps.probe_notes.get(name, ""),
            }
        )
    return rows


def _action_rows(caps: hsp.HostSandboxCapabilities, host: str) -> List[Dict[str, Any]]:
    """Per-action verdicts for this descriptor, in the spec's action-class order."""
    rows: List[Dict[str, Any]] = []
    for action in hsp.ACTION_CLASSES:
        verdict = hsp.check_action_capabilities(action, caps, host=host)
        rows.append(verdict.to_dict())
    return rows


def _describe_host(host: str) -> Dict[str, Any]:
    """The full read-only report for one host: contract snapshot + per-action verdicts."""
    caps = hsp.detect_host_capabilities(host)
    return {
        "host": host,
        "platform": caps.platform,
        "sandbox_mechanism": caps.sandbox_mechanism,
        "host_version": caps.host_version,
        "qualification_status": caps.host_qualification_status,
        "capabilities": _capability_rows(caps),
        "actions": _action_rows(caps, host),
        "probe_notes": dict(caps.probe_notes),
    }


def _write_human(report: Dict[str, Any], out: Any) -> None:
    """Render one host's report as plain aligned text."""
    header = "host {0}  platform={1}  sandbox_mechanism={2}".format(
        report["host"],
        report["platform"] or "?",
        report["sandbox_mechanism"] or "none",
    )
    if report.get("host_version"):
        header += "  version={0}".format(report["host_version"])
    if report.get("qualification_status"):
        header += "  qualification={0}".format(report["qualification_status"])
    out.write(header + "\n")
    for row in report["capabilities"]:
        mark = "yes" if row["supported"] else "NO"
        tag = " (runner-safety)" if row["runner_safety"] else ""
        out.write("  {0:<4} {1}{2}\n".format(mark, row["capability"], tag))
        if row["note"]:
            out.write("       why: {0}\n".format(row["note"]))
    out.write("  actions:\n")
    for row in report["actions"]:
        if row["satisfied"]:
            out.write("    ALLOWED  {0}\n".format(row["action"]))
        else:
            out.write(
                "    REFUSED  {0}  [{1}]  missing: {2}\n".format(
                    row["action"],
                    hsp.RUN_HOST_CAPABILITY,
                    ", ".join(row["missing"]),
                )
            )
        if row["unrepresented"]:
            out.write(
                "             not representable by this contract: {0}\n".format(
                    ", ".join(row["unrepresented"])
                )
            )


def _emit(
    args, command: str, target, reports: List[Dict[str, Any]], summary: str
) -> int:
    """Emit the report through the shared renderer boundary (agent/JSON) or as text."""
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        Evidence,
        select_output,
    )

    ctx = select_output(args)
    if ctx.is_agent or ctx.is_json:
        evidence_items: List[Evidence] = []
        diagnostics: List[Diagnostic] = []
        for r in reports:
            refused_actions = sorted(
                row["action"] for row in r["actions"] if not row["satisfied"]
            )
            ev_value: Dict[str, Any] = {
                "platform": r["platform"],
                "sandbox_mechanism": r["sandbox_mechanism"],
                "supported": sorted(
                    row["capability"] for row in r["capabilities"] if row["supported"]
                ),
                "allowed_actions": sorted(
                    row["action"] for row in r["actions"] if row["satisfied"]
                ),
                "refused_actions": refused_actions,
            }
            if r.get("host_version") is not None:
                ev_value["host_version"] = r["host_version"]
            if r.get("qualification_status") is not None:
                ev_value["qualification_status"] = r["qualification_status"]
            evidence_items.append(
                Evidence(key=r["host"], value=ev_value, status="clean")
            )
            if r.get("qualification_status") is not None:
                qual_label = str(r["qualification_status"])
                if r.get("host_version"):
                    qual_label = f"{qual_label} ({r['host_version']})"
                evidence_items.append(
                    Evidence(
                        key=f"{r['host']}:qualification",
                        value=qual_label,
                        status="clean",
                    )
                )
            for row in r["actions"]:
                if not row["satisfied"]:
                    missing_str = ", ".join(row["missing"])
                    diagnostics.append(
                        Diagnostic(
                            location=f"{r['host']}:{row['action']}",
                            rule=hsp.RUN_HOST_CAPABILITY,
                            detail=hsp.format_host_capability_finding(
                                host=r["host"],
                                capability=missing_str,
                                item=r["host"],
                                action=row["action"],
                            ),
                            severity="warning",
                        )
                    )

        res = CommandResult(
            command=command,
            status="clean",
            exit_code=0,
            summary=summary,
            diagnostics=diagnostics,
            evidence=evidence_items,
            data={
                "hosts": reports,
                "action_classes": list(hsp.ACTION_CLASSES),
                "runner_safety_capabilities": list(hsp.RUNNER_SAFETY_CAPABILITIES),
                "unrepresented_spec_capabilities": dict(
                    hsp.UNREPRESENTED_SPEC_CAPABILITIES
                ),
                "finding_code": hsp.RUN_HOST_CAPABILITY,
            },
            target=target,
            verified=True,
            complete=True,
        )
        return get_renderer(ctx).emit(res, ctx)

    out = sys.stdout
    for r in reports:
        _write_human(r, out)
    out.write("\n{0}\n".format(summary))
    return 0


def run_probe(args) -> int:
    """`aw host probe <host>`: execute the capability probes and report what they observed.

    Read-only with respect to the repository (see the module docstring's caveat about the
    sandbox probe's temporary jail). Exit contract is `(0, 2)`: 0 whenever the probes could
    run, whatever they concluded, because "this host cannot enforce X" is a legitimate ANSWER
    and not a failure of the asking; 2 only for a usage error such as conflicting output
    flags. There is deliberately no exit 1 - a capability the host lacks is reported by
    `preflight_host_capabilities` when an ACTION needs it, and refusing here would make an
    honest not-supported look like a broken command.
    """
    host = getattr(args, "host", None) or DEFAULT_HOSTS[0]
    report = _describe_host(host)
    supported = [r["capability"] for r in report["capabilities"] if r["supported"]]
    refused = [r["action"] for r in report["actions"] if not r["satisfied"]]
    summary = (
        "{0}: {1} of {2} capabilities supported; {3} of {4} actions refused".format(
            host,
            len(supported),
            len(report["capabilities"]),
            len(refused),
            len(report["actions"]),
        )
    )
    return _emit(args, "host probe", host, [report], summary)


def run_capabilities(args) -> int:
    """`aw host capabilities [host]`: print the capability contract and per-action verdicts.

    With no host, reports every host in `DEFAULT_HOSTS`. Same exit contract and same
    read-only posture as `run_probe`; the two differ in framing, not in safety: `probe` asks
    about ONE host, `capabilities` surveys the contract across hosts.
    """
    host = getattr(args, "host", None)
    hosts = [host] if host else list(DEFAULT_HOSTS)
    reports = [_describe_host(h) for h in hosts]
    total_refused = sum(
        1 for r in reports for row in r["actions"] if not row["satisfied"]
    )
    summary = "{0} host(s) reported; {1} (host, action) pair(s) refused".format(
        len(reports), total_refused
    )
    return _emit(args, "host capabilities", host, reports, summary)


def run_qualify(args) -> int:
    """`aw host qualify <host>`: execute isolated host qualification probes and save the registry.

    Currently supports ``kiro`` (spec ``72zaw-gop28``). Runs ``qualify_kiro_v3`` inside a
    disposable temporary directory (repository-read-only) and, when qualified and not
    ``--dry-run``, writes the TTL-bounded qualification registry JSON to ``--output`` or
    the default user-config path ``~/.config/agent-workflows/kiro-qualification-registry.json``
    with mode ``0o600``.

    Exit contract: ``0`` when qualified, ``1`` when qualification probes failed, ``2`` for
    usage or unsupported-host errors.
    """
    import os
    import tempfile
    from pathlib import Path

    from agent_workflows import host_capability_registry as hcr
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        Evidence,
        NextAction,
        select_output,
    )

    host = str(getattr(args, "host", None) or "kiro").strip().lower()
    ctx = select_output(args)
    if host != "kiro":
        msg = (
            f"Unsupported host for qualification: {host!r} "
            "(currently supported: kiro)."
        )
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="host qualify",
                status="error",
                exit_code=2,
                summary=msg,
                diagnostics=[
                    Diagnostic(
                        location=f"host:{host}",
                        rule="host.qualify.unsupported",
                        detail=msg,
                        severity="error",
                    )
                ],
                target=host,
                verified=True,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write(f"aw host qualify: {msg}\n")
        return 2

    executable = (
        str(getattr(args, "executable", None) or "kiro-cli").strip() or "kiro-cli"
    )
    raw_output = getattr(args, "output", None)
    out_path = (
        Path(str(raw_output)).expanduser()
        if raw_output
        else hcr.default_kiro_qualification_registry_path()
    )
    dry_run = bool(getattr(args, "dry_run", False))
    probe_sandbox = bool(getattr(args, "probe_sandbox", False))
    require_sandbox = bool(getattr(args, "require_sandbox", False))
    timeout_seconds = float(
        getattr(args, "timeout", hcr.DEFAULT_KIRO_PROBE_TIMEOUT_SECONDS)
        or hcr.DEFAULT_KIRO_PROBE_TIMEOUT_SECONDS
    )

    reg = hcr.HostCapabilityRegistry()
    with tempfile.TemporaryDirectory(prefix="aw-kiro-v3-qual-") as td:
        report = hcr.qualify_kiro_v3(
            td,
            registry=reg,
            executable=executable,
            probe_sandbox=probe_sandbox,
            require_sandbox=require_sandbox,
            timeout_seconds=timeout_seconds,
            operator="aw-host-qualify",
            source_type=hcr.SOURCE_OPERATOR_PROBE,
        )

    saved_path: str | None = None
    if report.qualified and not dry_run:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        reg.save_to_json(out_path)
        if os.name != "nt":
            try:
                os.chmod(out_path, 0o600)
            except OSError:
                pass
        saved_path = str(out_path)

    exit_code = 0 if report.qualified else 1
    ver_label = report.observed_version or "unknown"
    if report.qualified:
        if saved_path:
            summary = f"kiro {ver_label} qualified and saved to {saved_path}"
        else:
            summary = f"kiro {ver_label} qualified (dry-run; registry not written)"
    else:
        reason_text = "; ".join(report.reasons) or f"status={report.status}"
        summary = (
            f"kiro {ver_label} qualification failed ({report.status}): {reason_text}"
        )

    if ctx.is_agent or ctx.is_json:
        evidence_items = [
            Evidence(
                key="kiro:qualification",
                value=f"{report.status} ({ver_label})",
                status="clean" if report.qualified else "fail",
            ),
            Evidence(
                key="kiro:steps",
                value=[
                    {
                        "name": s.name,
                        "capability": s.capability,
                        "passed": s.passed,
                        "classification": s.classification,
                        "exit_code": s.exit_code,
                    }
                    for s in report.steps
                ],
                status="clean" if report.qualified else "fail",
            ),
        ]
        if saved_path:
            evidence_items.append(
                Evidence(key="registry_path", value=saved_path, status="clean")
            )
        diagnostics = [
            Diagnostic(
                location=f"kiro:{s.capability}",
                rule="host.qualify.step-failed",
                detail=f"{s.name}: {s.classification} (exit={s.exit_code})",
                severity="error",
            )
            for s in report.steps
            if not s.passed
        ]
        next_actions = (
            [
                NextAction(
                    command="aw host capabilities kiro",
                    description="verify promoted capabilities",
                )
            ]
            if report.qualified
            else [
                NextAction(
                    command="kiro-cli whoami",
                    description="verify Kiro CLI V3 login or KIRO_API_KEY",
                )
            ]
        )
        res = CommandResult(
            command="host qualify",
            status="clean" if report.qualified else "fail",
            exit_code=exit_code,
            summary=summary,
            diagnostics=diagnostics,
            evidence=evidence_items,
            next_actions=next_actions,
            data={
                "host": "kiro",
                "qualified": report.qualified,
                "status": report.status,
                "observed_version": report.observed_version,
                "registry_path": saved_path,
                "dry_run": dry_run,
                "reasons": list(report.reasons),
                "capability_statuses": dict(report.capability_statuses),
                "steps": [s.to_dict() for s in report.steps],
            },
            target="kiro",
            verified=True,
            complete=True,
            applied=bool(saved_path),
        )
        return get_renderer(ctx).emit(res, ctx)

    out = sys.stdout
    out.write(
        f"host kiro  version={ver_label}  status={report.status}  "
        f"qualified={'yes' if report.qualified else 'NO'}\n"
    )
    for step in report.steps:
        mark = "yes" if step.passed else "NO"
        out.write(
            f"  {mark:<4} {step.name}  [{step.capability}]  "
            f"classification={step.classification}  exit={step.exit_code}\n"
        )
    if saved_path:
        out.write(f"\nSaved qualification registry: {saved_path}\n")
    out.write(f"\n{summary}\n")
    return exit_code


__all__ = ["DEFAULT_HOSTS", "run_probe", "run_capabilities", "run_qualify"]

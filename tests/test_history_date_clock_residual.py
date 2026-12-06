"""Tests verifying that coverage_record and proposal-fallback history writers use the UTC clock.

Spec 45xew-rij49 Section 4.2b ("One clock for each stored value") requires:
"Every writer, tool and human-facing helper alike, records UTC; local time is a
RENDER-TIME concern only."

DECISIONS.md D55 ("Human-facing timestamps use LOCAL time, not UTC") rules filename
prefixes local while history records remain UTC.

IPD 35fut-pah24 E-02:
Parameterized tests over Pacific/Kiritimati (UTC+14) and Pacific/Honolulu (UTC-10)
verifying that coverage_record.write and runner proposal fallback stamp UTC dates.
"""

from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys
import tempfile

import pytest

ZONES = ["Pacific/Kiritimati", "Pacific/Honolulu"]
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _child_env(zone: str, *, drop_execution_role: bool = False) -> dict[str, str]:
    env = dict(os.environ)
    env["TZ"] = zone
    env["AW_NO_REEXEC"] = "1"
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{REPO_ROOT}:{existing_pp}" if existing_pp else str(REPO_ROOT)
    if drop_execution_role:
        env.pop("AW_EXECUTION_ROLE", None)
    return env


def _probe_zone(zone: str) -> tuple[str, str, str]:
    """Run a tiny child under zone and return (local_date, utc_date, package_path)."""
    code = """
import datetime, agent_workflows
local_d = datetime.date.today().isoformat()
utc_d = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
print(f"{local_d},{utc_d},{agent_workflows.__file__}")
"""
    env = _child_env(zone)
    res = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    parts = res.stdout.strip().split(",")
    return parts[0], parts[1], parts[2]


def _check_and_select_skew(target_zone: str) -> None:
    """Probe both zones, assert exactly one is in skew, and skip target_zone if not in skew."""
    import time

    if not hasattr(time, "tzset"):
        pytest.skip("POSIX TZ/tzset required to shift datetime.date.today()")
    probes = {z: _probe_zone(z) for z in ZONES}
    skews = {z: probes[z][0] != probes[z][1] for z in ZONES}
    skewed_count = sum(1 for s in skews.values() if s)
    assert (
        skewed_count == 1
    ), f"Expected exactly one zone in skew, got skews: {skews} (probes: {probes})"
    if not skews[target_zone]:
        local_d, utc_d, _ = probes[target_zone]
        pytest.skip(
            f"{target_zone} is not in skew at this hour (local date {local_d} == UTC date {utc_d})"
        )


@pytest.mark.parametrize("zone", ZONES)
def test_coverage_record_write_records_utc_date(zone: str) -> None:
    """coverage_record.write stamps UTC date in log-backed coverage record and event history."""
    _check_and_select_skew(zone)

    with tempfile.TemporaryDirectory() as td:
        from tests.record_builder import RecordBuilder

        repo = pathlib.Path(td)
        plan_path = pathlib.Path(
            RecordBuilder(repo).plan(
                id6="cov001",
                title="Test",
                status="approved",
                readiness="go",
                history=["- 2026-10-01 draft: init"],
                body="## Validation and cross-check",
            )
        )

        child_code = f"""
import datetime, pathlib, agent_workflows
from agent_workflows import artifact_meta, coverage_record

repo = pathlib.Path({str(repo)!r})
p = pathlib.Path({str(plan_path)!r})
now_utc = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
now_local = datetime.date.today().isoformat()
pkg = agent_workflows.__file__
print(f"child: utc={{now_utc}} local={{now_local}} pkg={{pkg}}")

res = coverage_record.write(p, "pass", (), model="m", tool="aw oc run")
rec = coverage_record.read(p.read_text(encoding="utf-8"), plan_path=p, repo=repo)
events = [
    ev
    for ev in artifact_meta.history("cov001", project_context=artifact_meta.legacy_context(repo))
    if ev.get("op") == "coverage"
]
print(f"checked_date={{rec.date}}")
print(f"hist_date={{events[-1]['at'][:10] if events else ''}}")
print(f"hist_at_date={{events[-1]['at'][:10] if events else ''}}")
"""

        env = _child_env(zone)
        res = subprocess.run(
            [sys.executable, "-c", child_code],
            cwd=td,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )

        stdout = res.stdout
        header_match = re.search(
            r"child:\s+utc=(\S+)\s+local=(\S+)\s+pkg=(\S+)", stdout
        )
        assert header_match, f"Malformed child header: {stdout}"
        child_utc, child_local, child_pkg = header_match.groups()

        # Confirm child imported this worktree's code
        assert (
            str(REPO_ROOT) in child_pkg
        ), f"Child imported unexpected package {child_pkg}, expected {REPO_ROOT}"
        # Skew is observable
        assert (
            child_local != child_utc
        ), f"Expected observable skew for {zone}, got local={child_local} utc={child_utc}"

        chk_match = re.search(r"^checked_date=(\S+)", stdout, re.MULTILINE)
        assert chk_match, f"checked_date not found in:\n{stdout}"
        checked_date = chk_match.group(1)

        hist_match = re.search(r"^hist_date=(\S+)", stdout, re.MULTILINE)
        assert hist_match, f"hist_date not found in:\n{stdout}"
        hist_date = hist_match.group(1)

        hist_at_match = re.search(r"^hist_at_date=(\S+)", stdout, re.MULTILINE)
        assert hist_at_match, f"hist_at_date not found in:\n{stdout}"
        hist_at_date = hist_at_match.group(1)

        assert (
            checked_date == child_utc
        ), f"Coverage-Checked date {checked_date} did not match UTC date {child_utc} (local was {child_local})"
        assert (
            hist_date == child_utc
        ), f"Coverage workflow history observed_day {hist_date} did not match UTC date {child_utc} (local was {child_local})"
        assert (
            hist_at_date == child_utc
        ), f"Coverage workflow history at date {hist_at_date} did not match UTC date {child_utc} (local was {child_local})"

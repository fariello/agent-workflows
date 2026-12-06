"""Tests for runnernorm Order 02 (22kiq-nok90): graduated Antigravity tools and pwatch.

The unambiguous source-checkout tools were graduated under the awocrunner
packaged-core + host-subcommand + compat-shim pattern:
  - tools/agy_sessions.py         -> agent_workflows.agy_sessions  -> `aw agy sessions`
  - tools/view-antigravity-jsonl.py -> agent_workflows.agy_view    -> `aw agy view`
  - tools/pwatch.py               -> agent_workflows.pwatch        -> `aw pwatch`

These tests assert:
1. Each `aw` surface forwards the raw argv tail verbatim to the packaged core's main().
2. `aw agy run`/`aw agy runagy`/`runipd` STILL resolve to the runipd driver (no collision
   from the `sessions`/`view` subcommands).
3. Legacy `aw agy exec` was retired in IPD 15ceh-vom86 (Set runnerspkg) and is refused by the CLI.
"""

from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import pytest

from agent_workflows import (
    agy_sessions,
    agy_view,
    cli,
    pwatch,
)
from agent_workflows.runners import agy as agy_runipd


def _run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    rc = 0
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else 1
    return rc, out.getvalue(), err.getvalue()


class AgySessionsSurfaceTests(unittest.TestCase):
    def test_forwarding_delegates_to_packaged_core(self):
        with mock.patch.object(agy_sessions, "main", return_value=0) as m:
            rc = cli.main(["agy", "sessions", "--json", "/some/dir"])
        self.assertEqual(rc, 0)
        m.assert_called_once_with(["--json", "/some/dir"])

    def test_antigravity_alias_delegates_identically(self):
        with mock.patch.object(agy_sessions, "main", return_value=0) as m:
            cli.main(["antigravity", "sessions", "--all"])
        m.assert_called_once_with(["--all"])

    @pytest.mark.core
    def test_help_forwards_to_core(self):
        rc, out, err = _run_cli(["agy", "sessions", "--help"])
        combined = out + err
        self.assertEqual(rc, 0, combined)
        self.assertIn("agy sessions", combined)


class AgyViewSurfaceTests(unittest.TestCase):
    def test_forwarding_delegates_to_packaged_core(self):
        with mock.patch.object(agy_view, "main", return_value=0) as m:
            rc = cli.main(["agy", "view", "--raw", "-"])
        self.assertEqual(rc, 0)
        m.assert_called_once_with(["--raw", "-"])

    def test_legacy_name_alias_delegates(self):
        with mock.patch.object(agy_view, "main", return_value=0) as m:
            cli.main(["agy", "view-antigravity-jsonl", "--match", "x"])
        m.assert_called_once_with(["--match", "x"])

    @pytest.mark.core
    def test_help_forwards_to_core(self):
        rc, out, err = _run_cli(["agy", "view", "--help"])
        combined = out + err
        self.assertEqual(rc, 0, combined)
        self.assertIn("agy view", combined)


class PwatchSurfaceTests(unittest.TestCase):
    def test_forwarding_delegates_to_packaged_core(self):
        with mock.patch.object(pwatch, "main", return_value=0) as m:
            rc = cli.main(["pwatch", "-M", "python", "--once"])
        self.assertEqual(rc, 0)
        m.assert_called_once_with(["-M", "python", "--once"])

    def test_help_forwards_to_core(self):
        rc, out, err = _run_cli(["pwatch", "--help"])
        combined = out + err
        self.assertEqual(rc, 0, combined)
        self.assertIn("pwatch", combined)


class NoAgyRunCollisionTests(unittest.TestCase):
    """OQ-02 invariant: `aw agy run`/`runagy` still resolve to the runipd driver."""

    def test_agy_run_still_routes_to_runipd(self):
        for alias in ("run", "runagy", "runipd"):
            with mock.patch.object(agy_runipd, "main", return_value=0) as m_ipd:
                with mock.patch.object(agy_sessions, "main", return_value=0) as m_sess:
                    with mock.patch.object(agy_view, "main", return_value=0) as m_view:
                        rc = cli.main(["agy", alias, "status", "run-xyz"])
            self.assertEqual(rc, 0)
            m_ipd.assert_called_once_with(["status", "run-xyz"])
            m_sess.assert_not_called()
            m_view.assert_not_called()

    @pytest.mark.core
    def test_agy_exec_surface_removed(self):
        # Set runnerspkg (15ceh-vom86) retired `aw agy exec`; invoking it must fail with usage error (exit 2).
        rc, out, err = _run_cli(["agy", "exec", "--help"])
        combined = out + err
        self.assertEqual(rc, 2, combined)
        self.assertIn("invalid choice", combined.lower())


if __name__ == "__main__":
    unittest.main()
